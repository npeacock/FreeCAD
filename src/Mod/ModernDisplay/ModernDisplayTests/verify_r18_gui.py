# verify_r18_gui.py -- R-18 file splits, slices 1-36.
# Slice 1: the preference-pack / addon-defaults cluster moved
# from ModernDisplayCmd.py to ModernDisplayPacks.py behind a
# re-export shim.  Slice 2: the delete guard + Settings toggle
# accessors (plus the three helpers both clusters share) moved
# to ModernDisplayDeleteGuard.py behind the same shim, with the
# guard's rebound state delegated live instead of copied.
# Slice 3: the selection cluster (switching observer, toggle
# accessors, drag manager, label/icon helpers, status readout)
# moved to ModernDisplaySelection.py behind the same shim,
# its rebound observer state delegated live.  Slice 4: the
# Guided F12/F8/F7 headless cluster (plus the
# profile_faces / tool_interval / tool_shape_from_faces
# helpers both sides call) moved from ModernDisplayGuided.py to
# ModernDisplayGuidedCore.py behind the Guided shim.  Slice
# 5: the Piece 2 revolve core (plus the _base_shape /
# _detect_from_tool helpers both sides call) moved from
# ModernDisplayGuided.py into the same GuidedCore behind
# the same shim.  Slice 6: the S6 spline headless core
# moved from ModernDisplaySketch.py to
# ModernDisplaySketchCore.py behind the Sketch shim.  Slice
# 7: the HX-1 sketch-contrast cluster moved from
# ModernDisplaySketch.py into the same SketchCore behind
# the same shim.  Slice 8: the headless core status /
# plane-pick / grid+snap cluster moved from
# ModernDisplaySketch.py into the same SketchCore behind
# the same shim (plane_entries stayed in Sketch then: it
# locally imported ModernDisplayGuided; it moved in
# slice 28).  Slice 9: the S2 dimension
# parse/spec cluster moved from ModernDisplaySketch.py
# into the same SketchCore behind the same shim (the
# apply/edit/driving dimension engine stays in Sketch;
# SketchCore gains the standard-library math import the
# moved parsers use, so the slice-6/7/8 exact-import
# checks now pin math alongside FreeCAD/Part/Sketcher).
# Slice 10: the rest of the S2/S9 dimension engine
# (apply/edit, index helpers, solver state, over-constrain
# check, driving/driven toggle, solver-status constants)
# moved from ModernDisplaySketch.py into the same
# SketchCore behind the same shim; the slice-9 staying-code
# witnesses now name dimension_anchor / cleanup_sketch
# (still in Sketch) instead of the engine that moved.
# Slice 11: the S10 modify cluster (Trim / Extend / Break,
# pick tolerances, endpoint helpers, extend-target search)
# plus _s8_closest_point_on_shape, the closest-point helper
# Trim/Break share with the S8 snap code, moved
# from ModernDisplaySketch.py into the same SketchCore
# behind the same shim.  Slice 12: the S11 offset /
# fillet / chamfer cluster (chain walk, offset helpers,
# corner find/geometry/ref-points, fillet and chamfer)
# moved from ModernDisplaySketch.py into the same
# SketchCore behind the same shim; the slice-11
# staying-code witness now names mirror_geometries
# (still in Sketch) instead of chain_walk, which moved.
# Slice 13: the S12 mirror / patterns / move / scale /
# copy cluster (selection validation, mirror + symmetric
# constraints, rectangular and circular patterns, move,
# copy, scale) moved from ModernDisplaySketch.py into
# the same SketchCore behind the same shim; the
# slice-11/12 staying-code witnesses and the slice-12
# fresh-import probe named tangent_points_from_point
# (then still in Sketch) instead of mirror_geometries,
# which moved.  Slice 14: the S7 constraint engine
# (catalogue, pick validation, constraint building +
# apply with rollback, phase prompts, nearest picks)
# moved from ModernDisplaySketch.py into the same
# SketchCore behind the same shim; the S14b palette
# icon helpers stay in Sketch (they read the Gui
# global).  Slice 15: the S8 snap / inference engine
# (candidates, ranking, create-point, target/hint text,
# inference apply, plus its origin snap tolerance and
# nearest-point / line-intersection /
# constraint-signature helpers) moved from
# ModernDisplaySketch.py into the same SketchCore
# behind the same shim; the S8b assumption log stayed in
# Sketch then (moved in slice 23), and the
# slice-11/12/13/14 staying-code witnesses and
# fresh-import probes named
# find_constraint_by_signature / cleanup_sketch (still
# in Sketch then) instead of the snap engine that
# moved.
# Slice 16: the S5 ellipse / slot / polygon / text
# create cluster (headless builders + live-box value
# helpers) moved from ModernDisplaySketch.py into the
# same SketchCore behind the same shim; its default-font
# search imports the standard-library glob locally, so
# the slice-6..15 exact-import checks now pin glob
# alongside math/FreeCAD/Part/Sketcher.  Slice 17: the
# S3 live-box values cluster (3-point / centre
# rectangle and Midpoint Line field + typed-point
# helpers) moved from ModernDisplaySketch.py into the
# same SketchCore behind the same shim; SketchCore's
# exact-import set is unchanged.  Slice 18: the
# constraint applicability / grey-out cluster moved
# from ModernDisplaySketch.py into the same SketchCore
# behind the same shim; its applicability check imports
# the standard-library itertools locally, so the
# slice-6..17 exact-import checks now pin itertools
# alongside math/glob/FreeCAD/Part/Sketcher.  Slice 19:
# the tangent-arc helper trio (arc parameters, endpoint
# tangent direction, tangent-arc placement) shared by
# the S3 chain and the S4 circles/arcs tools moved from
# ModernDisplaySketch.py into the same SketchCore behind
# the same shim, breaking the S3/S4 mutual dependency so
# each create cluster can follow as its own slice;
# SketchCore's exact-import set is unchanged.  Slice 20:
# the S3 create cluster (Line chain, Rectangles, Point,
# Midpoint Line, plus the axis snap tolerance and snap
# helpers) moved from ModernDisplaySketch.py into the
# same SketchCore behind the same shim; its Part /
# Sketcher imports stay in Sketch for the S4 cluster
# and the GUI, SketchCore's exact-import set is
# unchanged, and the earlier staying-code witnesses
# that named snap_to_origin / add_rectangle /
# add_tangent_arc now name cleanup_sketch /
# drag_live_values (still in Sketch then; the drag
# cluster moved in slice 24).  Slice 21: the
# S4 circles/arcs create cluster (circle parameters +
# builders, tangent-circle helpers, nearest-line pick,
# arc parameters + builders, arc end/apex/sweep
# helpers) moved from ModernDisplaySketch.py into the
# same SketchCore behind the same shim; SketchCore's
# exact-import set is unchanged, the S4 live-box
# values stay in Sketch, and the earlier staying-code
# witnesses that named arc_center_sweep now name
# circle_center_fields (still in Sketch).  Slice 22:
# the S4 live-box values cluster (Circle/Arc field
# lists and typed-point commit helpers) moved from
# ModernDisplaySketch.py into the same SketchCore
# behind the same shim; SketchCore's exact-import set
# is unchanged, and the earlier staying-code witnesses
# that named circle_center_fields / arc_tangent_fields
# now name set_slice / dimension_anchor (still in
# Sketch; cleanup_sketch / drag_live_values already
# witnessed in those checks then).  Slice 23: the S8b
# assumption-log cluster (decline-level constants,
# find-by-signature, inference revert, suppression-
# store wrappers) moved from ModernDisplaySketch.py
# into the same SketchCore behind the same shim.
# Deliberate leaf import: SketchCore now imports
# ModernDisplayAssumptions directly (the leaf imports
# nothing, so no cycle either order; Sketch keeps its
# own _Assumptions import for the manager), so the
# slice-6..22 exact-import checks now pin
# ModernDisplayAssumptions alongside
# math/glob/itertools/FreeCAD/Part/Sketcher, and the
# earlier staying-code witnesses / fresh-import probes
# that named find_constraint_by_signature now name
# dimension_anchor (still in Sketch; set_slice /
# cleanup_sketch already witness in those checks).
# Slice 24: the parameters / drag cluster (parameter-
# engine re-exports, sketch dimension binding wrappers,
# drag live/apex/commit values, exact-dimension
# appliers) moved from ModernDisplaySketch.py into the
# same SketchCore behind the same shim.  Deliberate
# leaf import: SketchCore now imports
# ModernDisplayParameters directly (the leaf imports
# only FreeCAD + standard library, so no cycle either
# order; Sketch keeps its own _Parameters import for
# the manager / palette), so the slice-6..23 exact-
# import checks now pin ModernDisplayParameters
# alongside ModernDisplayAssumptions / math / glob /
# itertools / FreeCAD / Part / Sketcher, and the
# earlier staying-code witnesses / fresh-import probes
# that named drag_live_values now name slice_active
# (still in Sketch; set_slice / dimension_anchor /
# cleanup_sketch already witnessed in those checks then).
# Slice 25: the SK-H1 sketch-health cleanup cluster
# (health toggle/state, bounded cleanup loop + refusal
# wording, constraint record / re-add helpers, plain-
# words readout, dimension anchor) moved from
# ModernDisplaySketch.py into the same SketchCore behind
# the same shim.  Deliberate leaf import: SketchCore now
# imports ModernDisplayRegistry directly (the leaf
# imports nothing, so no cycle either order; Sketch
# keeps its own _Registry import), so the slice-6..24
# exact-import checks now pin ModernDisplayRegistry
# alongside ModernDisplayAssumptions /
# ModernDisplayParameters / math / glob / itertools /
# FreeCAD / Part / Sketcher (the cluster's inner
# Sketcher / Part imports move verbatim; both were
# already in the set), and the earlier staying-code
# witnesses / fresh-import probes that named
# dimension_anchor / cleanup_sketch now name
# sketch_in_edit / finish_sketch (still in Sketch;
# set_slice / slice_active already witness in the
# later checks).  The SK-H1 core gate's fault-injection
# monkeypatch now targets the defining module
# (SketchCore._constraint_args_from_record), not the
# Sketch shim name.
# Slice 26: the Guided sketch helpers (sketch discovery /
# closure / open-gap records, the mark-open-lines-
# construction fix, the origin-plane / planar-face picks)
# moved from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim.  The
# cluster references no module global at all, so
# GuidedCore's exact-import set was unchanged then
# (FreeCAD / ModernDisplayParameters / Part; slice 29
# adds Sketcher, below) and the
# slice-4/5 exact-import checks were updated in slice
# 29 to pin Sketcher; its
# neighbours close_gaps_by_coincidence (reads the
# Sketcher global; moved in slice 29) and create_sketch
# (locally imports
# ModernDisplaySketch) stayed in Guided then, as did the S14
# visibility cluster in Sketch (slice_active / set_slice
# read the Gui global, so that cluster was deferred
# rather than forced into SketchCore).  Slice 27: the
# Guided document/Body helpers (ensure_document /
# doc_is_live / snapshot_live_doc / get_bodies /
# feature_parent_body) moved from
# ModernDisplayGuided.py into the same GuidedCore behind
# the Guided shim.  The cluster references only the App
# global (already imported there), segment-local names
# and builtins, so GuidedCore's exact-import set is
# unchanged then (FreeCAD / ModernDisplayParameters /
# Part; slice 29 adds Sketcher, below)
# and the slice-4/5/26 exact-import checks were updated
# in slice 29 to pin Sketcher; its neighbours active_body / ensure_body /
# active_body_explicit (read the Gui global) and
# body_choice_ambiguous stayed in Guided, and the
# slice-4/5/26 staying-code witnesses that named
# ensure_document now name ensure_body (still in
# Guided).  Slice 28: the plane-entries helper moved
# from ModernDisplaySketch.py into
# ModernDisplaySketchCore.py behind the Sketch shim.
# Deliberate core import: SketchCore now imports
# ModernDisplayGuidedCore directly for origin_planes /
# planar_faces instead of Sketch locally importing
# ModernDisplayGuided -- GuidedCore imports only
# FreeCAD / Part / Sketcher / the Parameters leaf and
# never Sketch, SketchCore or Guided, so SketchCore ->
# GuidedCore cannot cycle, and SketchCore-first pulls
# in GuidedCore but neither Sketch nor Guided
# (gate-proven both orders).  The slice-6..25
# exact-import checks now pin ModernDisplayGuidedCore
# alongside the leaves, and the earlier staying-code
# witnesses / fresh-import probes that named
# plane_entries now name set_slice (still in Sketch;
# slice_active / sketch_in_edit / finish_sketch
# already witness in those checks).  The S14
# visibility cluster stayed in Sketch (Gui global /
# SketcherGui).  Slice 29: the close-gaps helper
# (close_gaps_by_coincidence) moved from
# ModernDisplayGuided.py into ModernDisplayGuidedCore.py
# behind the Guided shim.  Deliberate App-level import:
# GuidedCore now imports Sketcher directly, guarded
# exactly as Guided guards it (Sketcher = None on
# failure, which the function's None check handles) --
# Sketcher is App-level (SketchCore already imports it
# at the top) and the function's only other global,
# open_gap_endpoints, has lived in GuidedCore since
# slice 26, so GuidedCore still never imports Guided,
# Sketch or SketchCore and there is no cycle either
# import order (gate-proven both orders).  The
# slice-4/5/26/27/28 exact-import checks now pin
# Sketcher alongside FreeCAD /
# ModernDisplayParameters / Part, and the slice-26
# staying-code witnesses / fresh-import probe that
# named close_gaps_by_coincidence now name
# create_guided_pad (still in Guided; create_sketch
# already witnessed in those checks).  create_sketch
# stayed in Guided: it locally imports
# imports ModernDisplaySketch, and a GuidedCore -> Sketch edge
# would cycle through the shim now that SketchCore
# imports GuidedCore (slice 28).  Slice 30: the guided
# Pocket core helpers (pocket_params_for_interval,
# TWO_DIMENSIONS_UNAVAILABLE / two_lengths_refusal,
# pocket_cut_interval, pocket_tool_shape_faces /
# pocket_tool_shape, pocket_removed_volume /
# pocket_removed_volume_faces, create_guided_pocket)
# moved from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim --
# the bounded helpers-first subset of the Pocket core
# (the Pocket panel stays in Guided's Gui-only block).
# The cluster reads only the App global (already
# imported in GuidedCore under the same alias) and
# GuidedCore-resident helpers (profile_faces,
# tool_shape_from_faces, _base_shape), so GuidedCore's
# exact-import set is unchanged and it still never
# imports Guided, Sketch or SketchCore (no cycle either
# import order, gate-proven both orders).  The slice-4
# staying-code witness that named
# pocket_params_for_interval then named hole_points
# (slice 35 repointed it to hole_presets_load;
# slice 36 repointed it to face_edges;
# slice 40 repointed it to
# fillet_removed_volume) (still in Guided; tool_shape / ensure_body already
# witness in that check).  Slice 31: the guided
# pattern / mirror core helpers
# (pattern_delta_volume, create_guided_linear_pattern,
# create_guided_polar_pattern, mirror_delta_volume,
# create_guided_mirror) moved from
# ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Pattern and Mirror panels stay in Guided's
# Gui-only block).  The cluster references only
# builtins (Exception / float / int / bool) -- no
# module global at all -- so GuidedCore's
# exact-import set is unchanged and it still never
# imports Guided, Sketch or SketchCore (no cycle
# either import order, gate-proven both orders).  No
# earlier staying-code witness named a moved name, so
# none was repointed.  Slice 32: the guided
# offset-plane helpers (MM_PER_IN,
# offset_plane_offset_mm, offset_plane_face_reason,
# create_guided_offset_plane) moved from
# ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Offset Plane panel stays in Guided's Gui-only
# block).  The cluster references only the App global
# (already imported in GuidedCore under the same
# alias), segment-local names and builtins, so
# GuidedCore's exact-import set is unchanged and it
# still never imports Guided, Sketch or SketchCore
# (no cycle either import order, gate-proven both
# orders).  No earlier staying-code witness named a
# moved name, so none was repointed.  Slice 33: the
# guided split cluster (SPLIT_PROFILE_MARGIN,
# _same_obj, split_tool_reason, split_tool_plane,
# split_tool_label, _plane_frame, split_tool_shape,
# split_preview_pieces, split_preview_volumes,
# _add_profile_rectangle, create_split_profile,
# split_extend_reason, split_misses_reason,
# create_guided_split) moved from
# ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Split Body panel stays in Guided's Gui-only
# block).  Import-home decision (deliberate): the
# cluster references only the App / Part / Sketcher
# globals (already imported in GuidedCore, Sketcher
# guarded exactly as in Guided), segment-local names
# and builtins, plus a lazy inner BOPTools import
# that moved verbatim inside split_preview_pieces
# and joins GuidedCore's exact-import witness list
# (the slice-4/5/26/27/28/29/30/31/32 exact-import
# checks now pin
# BOPTools alongside FreeCAD / ModernDisplayParameters
# / Part / Sketcher); the cluster's local re-imports
# of Part / Sketcher were not moved.  GuidedCore
# still never imports Guided, Sketch or SketchCore
# (no cycle either import order, gate-proven both
# orders).  The slice-32 staying-code witness named
# split_tool_plane, so it was repointed to
# sweep_profile_reason.  Slice 34: the hole thread
# table (_HOLE_THREAD_TABLE, _HOLE_THREAD_CLASS_G,
# _hole_thread_class_clearance,
# hole_thread_cut_diameter) moved from
# ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Hole core helpers and panel stay in Guided).
# Import-home decision (deliberate): the cluster
# references only segment-local names and builtins
# -- no module global at all -- so no new import
# was needed in GuidedCore and its exact-import
# set is unchanged; GuidedCore still never imports
# Guided, Sketch or SketchCore (no cycle either
# import order, gate-proven both orders).  The two
# tables are mutable containers, but nothing
# rebinds or mutates them (writer audit), so the
# plain re-export identity pinned below is exact.
# No earlier staying-code witness named a moved
# name, so none was repointed.  Slice 35: the
# guided Hole core helpers (hole_points, _hole_span,
# _hole_cylinder, _hole_cut_tool, _hole_drill_cone,
# hole_tool_shape, hole_centre_volumes,
# hole_removed_volume, create_guided_hole) moved
# from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Hole panel stays in Guided).
# Import-home decision (deliberate): the cluster
# references only the App / Part globals (already
# imported in GuidedCore under the same aliases),
# GuidedCore-resident helpers (_base_shape,
# hole_thread_cut_diameter), segment-local names
# and builtins, plus lazy inner ``import math as
# _math`` in _hole_cut_tool / _hole_drill_cone,
# which moved verbatim and joins GuidedCore's
# exact-import witness list (the earlier exact-
# import checks now pin math alongside BOPTools /
# FreeCAD / ModernDisplayParameters / Part /
# Sketcher); no new top-level import was needed.
# GuidedCore still never imports Guided, Sketch or
# SketchCore (no cycle either import order,
# gate-proven both orders).  Functions only, no
# rebound state (writer audit).  The slice-4/30/31/
# 32/33/34 staying-code witnesses and the slice-30/
# 34 fresh-interpreter witnesses named hole_points
# (and slice 30/34 also create_guided_hole /
# hole_tool_shape), so they now name
# hole_presets_load / enclosed_hollow_volume /
# full_round_for_face (still in Guided then).
# Slice 36: the hole presets + multi-thickness
# visibility pair (_HOLE_PRESET_PARAM_PATH,
# _HOLE_PRESET_PARAM_KEY, _hole_preset_param_group,
# hole_presets_load, hole_presets_save_all,
# hole_preset_get, _HOLE_PRESET_SHOW_KEY,
# hole_presets_shown, set_hole_presets_shown,
# _MULTI_THICKNESS_SHOW_KEY, multi_thickness_shown,
# set_multi_thickness_shown, _HOLE_PRESET_BUILTINS)
# moved from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Hole and Shell panels stay in Guided; the
# multi-thickness pair moved with the presets
# deliberately, since both share
# _hole_preset_param_group).  Import-home decision
# (deliberate): the cluster references only the App
# global (already imported in GuidedCore under the
# same alias), segment-local names and builtins,
# plus lazy inner ``import json as _json`` in
# hole_presets_load / hole_presets_save_all, which
# moved verbatim and joins GuidedCore's exact-import
# witness list (the earlier exact-import checks now
# pin json alongside BOPTools / FreeCAD /
# ModernDisplayParameters / Part / Sketcher / math);
# no new top-level import was needed.  GuidedCore
# still never imports Guided, Sketch or SketchCore
# (no cycle either import order, gate-proven both
# orders).  The builtins table is a mutable
# container, but nothing rebinds or mutates it
# (writer audit), so the plain re-export is exact.
# The slice-4/30/31/32/33/34/35 staying-code
# witnesses and the slice-30/34/35 fresh-interpreter
# witnesses named hole_presets_load, so they now
# name face_edges (still in Guided then;
# slice 40 repointed them to
# fillet_removed_volume).  Slice 37: the
# profile / tool core helpers (create_guided_pad,
# pad_volume, face_normal, sketch_regions,
# region_edges, create_shape_binder, tool_shape,
# detect_operation, detect_operation_faces) moved
# from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (route_click_to_sketch_region and create_sketch
# stay in Guided).  Import-home decision
# (deliberate): the cluster references only the App
# global (already imported in GuidedCore under the
# same alias), GuidedCore-resident helpers
# (profile_faces / tool_shape_from_faces /
# _detect_from_tool), segment-local names and
# builtins; no new top-level import was needed and
# GuidedCore's exact-import set is unchanged; it
# still never imports Guided, Sketch or SketchCore
# (no cycle either import order, gate-proven both
# orders).  Functions only, no rebound state
# (writer audit).  Moving sketch_regions /
# region_edges first unblocks the Loft / Sweep
# cores; the warn / scrub pair was audited and
# deferred (the scrub helper delegates to
# ModernDisplayPanelBase, whose guarded Gui / Qt
# imports do not belong in the headless core).
# Earlier staying-code / fresh-interpreter
# witnesses named create_guided_pad / tool_shape /
# detect_operation(_faces), so they now name
# route_click_to_sketch_region /
# enclosed_hollow_volume / full_round_for_face
# (still in Guided then; slice 40 repointed the
# last two to chamfer_removed_volume /
# shell_removed_volume).  Slice 38: the Loft / Sweep
# core helpers (loft_profile_reason,
# loft_delta_volume, create_guided_loft,
# sweep_profile_reason, sweep_path_reason,
# sweep_spine_meets_profile_reason,
# sweep_delta_volume, create_guided_sweep) moved
# from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Loft and Sweep panels stay in Guided; this
# is the cluster slice 37 unblocked).  Import-home
# decision (deliberate): the cluster references
# only GuidedCore-resident helpers (sketch_regions
# / open_endpoints / profile_faces) and builtins
# -- no module global at all -- so no new import
# was needed and GuidedCore's exact-import set is
# unchanged; it still never imports Guided, Sketch
# or SketchCore (no cycle either import order,
# gate-proven both orders).  Functions only, no
# rebound state (writer audit).  The warn / scrub
# pair stays deferred (the scrub helper delegates
# to ModernDisplayPanelBase, whose guarded Gui /
# Qt imports do not belong in the headless core).
# Earlier staying-code / fresh-interpreter
# witnesses (slices 31-33) named
# loft_profile_reason / create_guided_loft /
# sweep_profile_reason, so they now name
# face_edges / enclosed_hollow_volume /
# full_round_for_face / create_guided_shell
# (still in Guided then; slice 40 repointed
# them to the removed-volume trio and
# _warn_dangerous_swallow).  Slice 39: the Fillet /
# Chamfer / Shell tangent-chain and closed-loop
# helpers (_unit, _edge_tangent_at,
# _is_subtractive_feature, closed_loop_distinct,
# closed_loop_coincides, tangent_chain_edges,
# _face_normal_at, tangent_chain_faces) moved
# from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided shim
# (the Fillet, Chamfer, Shell and Pattern panels
# stay in Guided).  Import-home decision
# (deliberate): the cluster references only
# segment-local names and builtins -- no module
# global at all -- so no new import was needed
# and GuidedCore's exact-import set is unchanged;
# it still never imports Guided, Sketch or
# SketchCore (no cycle either import order,
# gate-proven both orders).  Functions only, no
# rebound state (writer audit).  The
# removed-volume trio and the warn / scrub pair
# stay in Guided (the scrub helper delegates to
# ModernDisplayPanelBase, whose guarded Gui / Qt
# imports do not belong in the headless core), so
# that pair still needs a deliberate home
# decision.  No earlier staying-code /
# fresh-interpreter witness named a slice-39
# name, so none needed repointing.  Slice 40:
# the Fillet / Chamfer / Shell face / base
# helpers and create functions
# (enclosed_hollow_volume, full_round_for_face,
# face_edges, fillet_edge_to_base,
# fillet_face_to_base, chamfer_edge_to_base,
# chamfer_face_to_base, shell_face_to_base,
# create_guided_fillet, create_guided_chamfer,
# create_guided_shell) moved from
# ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided
# shim (the Fillet, Chamfer and Shell panels
# stay in Guided, as do the removed-volume trio
# and the warn / scrub pair).  Import-home
# decision (deliberate): the cluster references
# only the Part global (already imported in
# GuidedCore under the same name), segment-local
# names and builtins, so no new import was
# needed and GuidedCore's exact-import set is
# unchanged; it still never imports Guided,
# Sketch or SketchCore (no cycle either import
# order, gate-proven both orders).  Functions
# only, no rebound state (writer audit).  The
# removed-volume trio and the warn / scrub pair
# stay in Guided (the scrub helper delegates to
# ModernDisplayPanelBase, whose guarded Gui / Qt
# imports do not belong in the headless core),
# so that pair still needs a deliberate home
# decision.  Earlier staying-code /
# fresh-interpreter witnesses named face_edges /
# enclosed_hollow_volume / full_round_for_face /
# create_guided_shell, so they now name
# fillet_removed_volume /
# chamfer_removed_volume /
# shell_removed_volume /
# _warn_dangerous_swallow (still in Guided; the
# slice-39 staying check, which already named
# the trio and the warn helper, now names
# create_sketch / route_click_to_sketch_region /
# ensure_body instead).
# Slice 42 (Lane G; slice 41 is Lane S): the
# edit-snapshot helpers-first subset plus the
# feature_midplane / write_side_type pair
# (_binder_profile_parts, _profile_link_parts,
# _axis_snapshot_parts, _hole_face_parts,
# stored_profile_link_broken, sketch_consumers,
# flow_return_target, _linksub_pair, _link_pair,
# _link_sub_count, _whole_sketch_link,
# _split_body_tool, _friendly_type_name) moved
# from ModernDisplayGuided.py into
# ModernDisplayGuidedCore.py behind the Guided
# shim.  Import-home decision (deliberate): the
# cluster references only GuidedCore-resident
# helpers (sketch_regions / region_edges,
# slice 37; get_bodies, slice 27), segment-local
# names and builtins -- no module global at all
# -- so no new import was needed and
# GuidedCore's exact-import set is unchanged
# (the GuidedCore import surface stays frozen
# for the parallel lanes); it still never
# imports Guided, Sketch or SketchCore (no
# cycle either import order, gate-proven both
# orders).  Functions only, no rebound state
# (writer audit).  The edit-snapshot remainder
# stays in Guided: _GUIDED_EDIT_KIND /
# _GUIDED_EDIT_COMMAND derive from the Registry
# at import time (a GuidedCore Registry import
# would change the frozen import surface --
# serial only), _announce_guided_edit_fallback
# and _edit_snapshot_dict read the Gui global,
# LAST_GUIDED_EDIT_FALLBACK is rebound by gates
# and edit_snapshot_for_feature is
# monkeypatched on the Guided module.  No
# earlier staying-code / fresh-interpreter
# witness named a slice-42 name, so none needed
# repointing.
# Slice 41: the S14 visibility helpers-first subset
# (the four _VIS_* constants, geometry_visual_layer /
# set_geometry_visual_layer, geometry_stable_id,
# category_geo_ids, category_constraint_indices,
# sketch_category_visible, sketch_visibility_state,
# set_sketch_category_visible and
# set_constraint_category_visible) moved from
# ModernDisplaySketch.py into
# ModernDisplaySketchCore.py behind the Sketch shim
# (the palette visibility rows stay in Sketch).
# Import-home decision (deliberate):
# set_sketch_category_visible calls
# set_geometry_visual_layer, whose guarded inner
# import SketcherGui moved verbatim -- a Gui-layer
# import inside this Gui workbench, attempted only
# when called; headless it fails and the function
# returns False, exactly as before, so SketchCore's
# import-time and headless behaviour is unchanged
# and its exact-import witness lists (slices 6-25
# and 28, plus slice 41's own) gain the inner
# SketcherGui entry; the slice-28 check no longer
# pins SketcherGui absent from SketchCore (it still
# pins it absent from GuidedCore, whose import
# surface is unchanged).  slice_active / set_slice
# stay in Sketch (Gui global) and remain the
# staying-code witnesses, so no witness repointing
# was needed.  Constants are literals / a tuple,
# no rebound state, no monkeypatch writers (writer
# audit), so a plain re-export is exact.
# Slice 43: the nineteen Gui command classes plus
# _show_dialog moved from ModernDisplayCmd.py into the
# new ModernDisplayCommands.py behind the Cmd shim
# (the registry still names ModernDisplayCmd as the
# owning module and InitGui registers from Cmd).
# Import-home decision (deliberate): the classes
# resolve their plain-function globals directly from
# the defining modules (ModernDisplayPacks,
# ModernDisplayDeleteGuard, ModernDisplaySelection),
# never through the Cmd shim; none of those modules
# imports Cmd or Commands, and Commands never imports
# Cmd, so no cycle either import order.  The lazy
# inner imports (Palette / TaskStrip / FirstRun /
# Timeline, FreeCADGui / PySide in _show_dialog) stay
# verbatim inside Activated() / _show_dialog.  No
# rebound state, no monkeypatch writers (writer
# audit), so a plain re-export is exact.  The three
# earlier staying-code witnesses that named command
# classes as Cmd-resident (slices 1-3) now name
# ModernDisplayCommands as their home; check names
# and counts unchanged.  Slice 44 (final slice): the
# removed-volume trio (fillet_removed_volume /
# chamfer_removed_volume / shell_removed_volume) moved
# verbatim from ModernDisplayGuided into
# ModernDisplayGuidedCore behind the Guided shim, and
# the warn / scrub pair it calls got a headless home
# first -- the new leaf ModernDisplayRollback (imports
# FreeCAD (App) and the Events leaf only, never Gui /
# Qt / a panel module) hosts scrub_rollback_or_warn
# verbatim out of ModernDisplayPanelBase plus
# _warn_dangerous_swallow verbatim out of Guided.
# Import-home decision (deliberate, serial):
# GuidedCore imports the warn helper from the leaf
# and delegates its _scrub_rollback_or_warn to it,
# PanelBase delegates to the same leaf (both call-time
# lookups, so replacing the leaf function is honoured
# by panel, assembly, core and trio scrubs alike);
# GuidedCore exact-import set gains the leaf and
# nothing else (every earlier exact-import witness
# list updated together), it still never imports
# Guided, Sketch, SketchCore or PanelBase, and the
# leaf imports none of them, so no cycle in any fresh
# import order.  Scrub semantics unchanged and
# fail-closed (F11 / R-7): scrub first through the
# events service (the timeline hook
# remove_from_rollback_excluded when loaded, the
# provable direct scrub when not), never delete on
# False, doc.RollbackExcluded never holds a deleted
# object.  No rebound state, no monkeypatch writers
# on the five names (writer audit), so the plain
# re-export plus the two delegates are exact; the
# gate monkeypatch point is the defining leaf.
# Earlier staying-code / fresh-interpreter witnesses
# named the trio and the warn / scrub pair, so they
# now name the edit-snapshot remainder, create_sketch,
# route_click_to_sketch_region and active_body (the
# Guided top level that stays, with the Gui panel
# block); check names and counts unchanged.
# This gate pins the split contract
# for all of them: every old
# ModernDisplayCmd.<name> / ModernDisplayGuided.<name> /
# ModernDisplaySketch.<name> path
# resolves to the same object as the new home's <name>
# (identity, not a copy), the moved definitions live in the
# new module only, no new module imports its shim host (shim
# direction Cmd -> Packs / DeleteGuard / Selection /
# Commands, Guided -> GuidedCore and Sketch -> SketchCore,
# no cycle in either fresh-interpreter
# import order), the command classes live in Commands
# behind the Cmd shim, a pack
# apply/revert round-trip on this throwaway HOME restores the
# exact pre-apply parameter state, and toggles flipped
# through the old Cmd path read back through the new paths
# (and restore).
import ast as _ast
import os as _os
import subprocess as _subprocess
import sys as _sys
import tempfile as _tempfile
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "r18_gui", "VERIFY_R18_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r18_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


poll = _harness.poll


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


QtCore.QTimer.singleShot(300000, _rec.finish)
Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_r18")

# Every name the R-18 slice moved (46 functions + 12 constants).
MOVED = """PACK_NAME NORMAL_SELECTION GREEDY_SELECTION PACK_PARAMS
ALTERNATIVE_NAV RIBBON_LAYOUT_NAME RIBBON_DATA_DIRNAME
RIBBON_STRUCTURE_NAME PIEMENU_PRESET_NAME SEARCHBAR_DEFAULTS_NAME
PIEMENU_BACKUP_NAME SEARCHBAR_BACKUP_NAME _addon_dir pack_cfg_path
_backup_path _group _get _set _remove _has _selection_style
_set_selection_style _parse_cfg _coerce ribbon_layout_path
_ribbon_data_dir _ribbon_structure_path _ribbon_addon_dir
ribbon_available _load_live_structure _merge_layout _unmerge_layout
_live_ribbon _rebuild_live_ribbon _remove_stale_ribbon_panels
_sync_live_ribbon apply_ribbon_layout revert_ribbon_layout apply_pack
apply_alternative_nav revert_to_stock read_back piemenu_preset_path
_piemenu_addon_dir piemenu_available _piemenu_backup_path _param_has
apply_piemenu_presets revert_piemenu_presets searchbar_defaults_path
_searchbar_addon_dir searchbar_available _searchbar_backup_path
searchbar_cache_path searchbar_cache_exists warm_searchbar_cache
apply_searchbar_defaults revert_searchbar_defaults""".split()

# Every name R-18 slice 2 moved (45 functions + 1 class + 4
# state names, including the three shared helpers).
MOVED_S2 = """_moderndisplay_param_group _active_workbench_name
_visible_refusal _DELETE_GUARD_OBSERVER _DELETE_DIALOG
_DELETE_GUARD_RECORDS _DELETE_GUARD_PENDING _doc_is_live
delete_guard_enabled set_delete_guard
tree_double_click_guided_edit_enabled
set_tree_double_click_guided_edit versions_enabled
set_versions_panel macros_enabled set_macros_panel
quick_bar_enabled form_tools_enabled assembly_tools_enabled
set_assembly_tools guided_joint_panel_enabled
set_guided_joint_panel assembly_status_banner_enabled
set_assembly_status_banner
assembly_interference_on_solve_enabled
set_assembly_interference_on_solve set_form_tools set_quick_bar
shell_table_validation_enabled set_shell_table_validation
confirm_key_enabled set_confirm_key _body_name_of
_is_external_dependent _joint_like_kind _joint_like_targets
find_delete_dependents delete_guard_should_show
_delete_guard_panel_active _delete_guard_dialog_open
_scrub_deleted_from_rollback _hide_stale_shapes
_restore_hidden _make_delete_warning_dialog
_DeleteGuardObserver _delete_guard_handle_all
_delete_guard_handle_record _on_delete_dialog_closed
install_delete_guard delete_guard_installed""".split()



# Every name R-18 slice 3 moved (24 functions + 2 classes +
# 7 constants/state names).
MOVED_S3 = """SURFACE_TYPEIDS classify_object
selection_switch_target selection_switching_explicit
selection_switching_enabled ensure_selection_switching_default
set_selection_switching instant3d_enabled set_instant3d
MODERN_COMMAND_ICONS _menu_text_without_ellipsis
modern_command_label modern_command_pixmap modern_command_icon
modern_workbench_icon _SELECTION_OBSERVER
_SelectionSwitchObserver install_selection_observer
selection_observer_installed _DRAG_MANAGER
install_drag_manager drag_manager_installed
_STATUSBAR_OBSERVER _STATUSBAR_TIMER _SUBELEMENT_KINDS
selection_status_text status_readout_enabled set_status_readout
_StatusBarSelectionObserver _schedule_statusbar_refresh
_refresh_statusbar_selection install_statusbar_observer
statusbar_observer_installed""".split()


# Every name R-18 slice 4 moved (18 functions defined in
# GuidedCore + 3 parameter-engine aliases + 7 refusal
# strings, including the three shared helpers).
MOVED_S4 = """profile_faces tool_interval tool_shape_from_faces
LOFT_CONDITION_UNAVAILABLE LOFT_GUIDE_UNAVAILABLE
SWEEP_TAPER_TWIST_UNAVAILABLE SWEEP_PATH_DISTANCE_UNAVAILABLE
SWEEP_FULL_EXTENTS_UNAVAILABLE loft_condition_refusal
sketch_plane_normal loft_profiles_order_reason
sweep_same_plane_reason chain_wire_for_edge
sweep_edge_meets_profile_reason UPTOFACE_PARALLEL
UPTOFACE_COPLANAR _planar_face_plane uptoface_target_refusal
uptoface_distance uptoface_effective_length
first_face_distance uptofirst_effective_length
_invalid_object_names feature_expression _feature_path_value
_feature_set_path_value bind_feature_to_expression
unbind_feature""".split()


# Every name R-18 slice 5 moved (14 revolve-core functions +
# the 2 shared helpers _base_shape / _detect_from_tool).
MOVED_S5 = """_base_shape _detect_from_tool _norm_axis_ref
resolve_axis axis_candidates profile_plane axis_line
axis_refusal_reason axis_label revolve_angle_intervals
revolve_tool_shape_from_faces revolve_tool_shape
detect_operation_revolve detect_operation_revolve_faces
profile_crosses_axis create_guided_revolution""".split()


# Every name R-18 slice 6 moved (12 spline functions + the
# 2 handle constants).
MOVED_S6 = """SPLINE_HANDLE_FRAC SPLINE_HANDLE_EXTEND
_spline_points_ok fit_spline_curve control_spline_curve
spline_natural_tangents spline_handle_points_fitpoint
spline_handle_points_controlpoint spline_passes_through
_add_spline_origin add_spline_fitpoint
add_spline_controlpoint rebuild_spline_fitpoint
rebuild_spline_controlpoint""".split()


# Every name R-18 slice 7 moved (11 HX-1 contrast functions
# + 4 constants).
MOVED_S7 = """VIEW_PARAM_GROUP _SKETCH_EDIT_COLOR_DEFAULTS
_CONTRAST_CANDIDATES SKETCH_CONTRAST_MINIMUM _packed_to_rgb
_rgb_to_packed _relative_luminance contrast_ratio
canvas_backgrounds contrasting_rgb color_contrasts_canvas
apply_sketch_edit_contrast restore_sketch_edit_contrast
ensure_sketch_contrast ensure_visible_sketch_contrast""".split()


# Every name R-18 slice 8 moved (17 core status / plane /
# grid+snap functions + 5 constants; plane_entries stayed
# then, moved in slice 28).
MOVED_S8 = """SKETCH_PARAM_GROUP ORIGIN_PLANE_ROLES sketch_status
sketch_summary is_origin_plane planar_face_support
resolve_plane_pick DATUM_PLANE_SIZE DATUM_PLANE_OFFSET
DATUM_PLANE_TOL ray_plane_hit _origin_plane_hit
_planar_face_hit hit_test_plane_pick sketcher_params snap_params
set_snap grid_visible set_grid_visible snap_checkbox_state
apply_modern_sketch_defaults restore_sketch_defaults""".split()


# Every name R-18 slice 9 moved (11 dimension parse/spec
# functions; the apply/edit/driving engine stayed).
MOVED_S9 = """parse_dimension_value _parse_signed_value
parse_angle_value format_dimension_value
dimension_spec_for_edge dimension_spec_for_point
_point_of_ref _geo_type dimension_spec_for_pair
spec_measured_value _constraint_for_spec""".split()


# Every name R-18 slice 10 moved (14 dimension-engine
# functions + 8 solver/dimensional constants).
MOVED_S10 = """apply_dimension edit_dimension
dimension_current_value dimensional_constraint_indices
all_dimensional_constraint_indices dimension_is_driving
_SOLVE_OK _SOLVE_ERROR _SOLVE_REDUNDANT _SOLVE_CONFLICTING
_SOLVE_OVERCONSTRAINED _SOLVE_MALFORMED
_SOLVE_INVALID_GEOMETRY _DIMENSIONAL_TYPES solver_state
check_dimension_overconstrains apply_dimension_driven
_dimension_ref_geos _driving_dimension_conflicts
_describe_constraint set_dimension_driving
toggle_dimension_driving""".split()


# Every name R-18 slice 11 moved (9 modify-cluster
# functions + 4 pick/extend constants, including the
# closest-point helper shared with the staying snap code).
MOVED_S11 = """_s8_closest_point_on_shape S10_PICK_TOL_MM
S10_BREAK_ENDPOINT_TOL_MM S10_EXTEND_TARGET_EPS_MM
S10_EXTEND_TYPES _s10_geo_endpoints _s10_nearest_end
trim_edge extend_target _s10_extend_target_line
_s10_extend_target_arc extend_edge break_edge""".split()


# Every name R-18 slice 12 moved (13 offset/fillet/chamfer
# functions + 6 pick/chain/corner/offset constants).
MOVED_S12 = """S11_PICK_TOL_MM S11_CHAIN_TOL_MM
S11_CORNER_TOL_MM S11_OFFSET_TYPES S11_OFFSET_JOIN
S11_OFFSET_MIN_MM chain_walk _s11_chain_wire
_s11_offset_edges_to_geometry _s11_add_offset_geos
_s11_offset_single_line offset_chain
offset_distance_to_chain find_corner _s11_corner_geometry
_s11_ensure_coincident _s11_corner_ref_points
fillet_corner chamfer_corner""".split()


# Every name R-18 slice 13 moved (13 mirror/pattern/move/
# scale/copy functions + 4 pick/type/ref constants).
MOVED_S13 = """S12_PICK_TOL_MM S12_CIRCPAT_TYPES
S12_SCALE_TYPES S12_MIRROR_REF _s12_valid_ids
mirror_geometries add_symmetric_constraints
rectangular_pattern _s12_rotate_point
_s12_rotate_geometry circular_pattern move_geometries
copy_geometries _s12_scale_point _s12_scaled_geometry
_s12_joint_constraints scale_geometries""".split()


# Every name R-18 slice 14 moved (18 constraint-engine
# functions + 5 type/text constants).
MOVED_S14 = """_S7_CENTER_TYPES _S7_LINE_TYPE _S7_RC_TEXT
CURVATURE_UNAVAILABLE _S7_PICK_WHAT
modern_constraint_catalog _s7_catalog_entry _s7_geo
_s7_geo_type _s7_point_ok _s7_pick_point _s7_pick_geo
_s7_line_angle_deg _s7_rollback _s7_rc_message
_s7_build_constraints _s7_note apply_modern_constraint
constraint_phase_prompt nearest_geo_ref
nearest_center_ref line_center_point
nearest_line_center""".split()


# Every name R-18 slice 15 moved (14 snap/inference
# functions + 5 tolerance/table constants).
MOVED_S15 = """ORIGIN_SNAP_MM nearest_point_ref
_line_intersection _constraint_signature
_constraint_signatures SNAP_TOL_MM _S8_SNAP_PRIORITY
_S8_SNAP_RULE _S8_GEO_LABEL _s8_geo_label
tangent_points_from_point perpendicular_foot
snap_to_grid snap_candidates best_snap
snap_create_point _s8_snap_target_text
_s8_snap_hint_text apply_snap_inference""".split()


# Every name R-18 slice 16 moved (23 S5 create
# functions: ellipse, slot, polygon and text).
MOVED_S16 = """ellipse_minor_radius _ellipse_raw_params
ellipse_params _add_ellipse_axes add_ellipse
ellipse_phase1_fields ellipse_phase1_point
ellipse_phase2_fields ellipse_phase2_point
slot_centers slot_arcs _slot_joint_constraints
add_slot slot_phase2_fields slot_phase2_point
slot_phase3_radius slot_phase3_fields
polygon_points add_polygon polygon_fields
polygon_point default_text_font add_text""".split()


# Every name R-18 slice 17 moved (8 S3 live-box value
# functions: 3-point / centre rectangle, Midpoint Line).
MOVED_S17 = """rect_3point_phase1_fields
rect_3point_phase1_point rect_3point_phase2_fields
rect_3point_phase2_point rect_center_fields
rect_center_corner midline_fields midline_end""".split()


# Every name R-18 slice 18 moved (3 constraint
# applicability / grey-out functions).
MOVED_S18 = """constraint_applicable
selection_refs_from_subelements
constraint_greyout""".split()


# Every name R-18 slice 19 moved (3 tangent-arc helper
# functions).
MOVED_S19 = """tangent_arc_params
tangent_arc_start_dir
add_tangent_arc_at""".split()


# Every name R-18 slice 20 moved (the S3 create cluster:
# 1 constant + 12 functions).
MOVED_S20 = """AXIS_SNAP_DEG snap_to_origin snap_line_axis
add_chain_segment add_tangent_arc restore_chain_tail
rect_corners_2point rect_corners_3point
rect_corners_center add_rectangle add_point
midpoint_line_endpoints add_midpoint_line""".split()


# Every name R-18 slice 21 moved (the S4 circles/arcs
# cluster: 21 functions).
MOVED_S21 = """_add_circle_geo circle_center_diameter_params
add_circle_center_diameter circle_2point_params
add_circle_2point circle_3point_params
add_circle_3point line_point_dir
tangent_circle_candidates tangent_circle_center
tangent_circle_preview add_circle_2tangent
nearest_line_ref arc_3point_params add_arc_3point
arc_3point_end arc_apex_from_radius
arc_center_params add_arc_centerpoint arc_center_end
arc_center_sweep""".split()


# Every name R-18 slice 22 moved (the S4 live-box
# values cluster: 12 functions).
MOVED_S22 = """circle_center_fields circle_center_point
circle_2point_fields circle_2point_second
circle_3point_phase2_fields circle_2tangent_fields
arc_3point_phase1_fields arc_center_phase1_fields
arc_center_start arc_center_phase2_fields
arc_tangent_fields tangent_arc_end""".split()


# Every name R-18 slice 23 moved (the S8b assumption-log
# cluster: 5 constants + 11 functions).
MOVED_S23 = """S8B_DOC_PROP S8B_PARAM_GROUP S8B_PARAM_KEY
S8B_LEVELS S8B_LEVEL_LABELS find_constraint_by_signature
revert_inference doc_suppressed_rules doc_suppress_rule
doc_unsuppress_rule never_suppressed_rules
never_suppress_rule never_unsuppress_rule
suppression_scopes suppression_scope
is_rule_suppressed""".split()


# Every name R-18 slice 24 moved (the parameters / drag
# cluster: 5 constants + 13 parameter-engine aliases +
# 11 functions).
MOVED_S24 = """PARAMETERS_OBJECT_NAME PARAMETERS_GROUP
PARAMETER_UNITS expression_is_shaped
get_parameters_object list_parameters
is_valid_parameter_name normalize_expression
display_expression add_parameter set_parameter_value
set_parameter_expression rename_parameter
find_parameter_references delete_parameter
_invalid_object_names resolve_dimension_text
dimension_expression _dimensional_constraint_type
bind_dimension_to_expression unbind_dimension
DRAG_TOOLS _S14_CREATE_TOOLS drag_live_values
drag_arc_apex_values drag_commit_point
apply_rect_exact_dims apply_line_exact_length
apply_arc_exact_chord""".split()


# Every name R-18 slice 25 moved (the SK-H1 sketch-health
# cleanup cluster: 4 constants + 20 functions).
MOVED_S25 = """_SK_H1_MAX_PASSES _SK_H1_UNUSED_REF
_SKETCH_HEALTH_PARAM_KEY sketch_health_enabled
set_sketch_health_enabled sketch_health_state
_conflict_pair cleanup_refusal _short_refusal_reason
_constraint_record _constraint_args_from_record
_constraint_record_matches _readd_constraint
_find_cleanup_twin cleanup_sketch _fmt_num
_GEOMETRY_FREE_DOF _describe_geometry
_constraint_gloss _geometry_free_dof
_unconstrained_geometries health_readout
health_readout_for_state dimension_anchor""".split()


# Every name R-18 slice 26 moved (the Guided sketch
# helpers: 13 functions, no constants).
MOVED_S26 = """find_sketches sketch_is_closed
sketch_fully_closed _open_end_records open_endpoints
open_gap_points open_gap_endpoints open_gap_geometries
nearest_gap_distance mark_open_geometry_construction
origin_planes _plane_base_feature planar_faces""".split()


# Every name R-18 slice 27 moved (the Guided
# document/Body helpers: 5 functions, no constants).
MOVED_S27 = """ensure_document doc_is_live
snapshot_live_doc get_bodies
feature_parent_body""".split()


# Every name R-18 slice 28 moved (the Sketch plane-entries
# helper: 1 function, no constants).
MOVED_S28 = """plane_entries""".split()


# Every name R-18 slice 29 moved (the Guided close-gaps
# helper: 1 function, no constants).
MOVED_S29 = """close_gaps_by_coincidence""".split()


# Every name R-18 slice 30 moved (the guided Pocket core
# helpers: 8 functions, 1 constant).
MOVED_S30 = """pocket_params_for_interval
TWO_DIMENSIONS_UNAVAILABLE two_lengths_refusal
pocket_cut_interval pocket_tool_shape_faces
pocket_tool_shape pocket_removed_volume
pocket_removed_volume_faces
create_guided_pocket""".split()


# Every name R-18 slice 31 moved (the guided pattern /
# mirror core helpers: 5 functions, no constants).
MOVED_S31 = """pattern_delta_volume
create_guided_linear_pattern
create_guided_polar_pattern mirror_delta_volume
create_guided_mirror""".split()


# Every name R-18 slice 32 moved (the guided
# offset-plane helpers: 3 functions, 1 constant).
MOVED_S32 = """MM_PER_IN offset_plane_offset_mm
offset_plane_face_reason
create_guided_offset_plane""".split()


# Every name R-18 slice 33 moved (the guided split
# cluster: 13 functions, 1 constant).
MOVED_S33 = """SPLIT_PROFILE_MARGIN _same_obj
split_tool_reason split_tool_plane split_tool_label
_plane_frame split_tool_shape split_preview_pieces
split_preview_volumes _add_profile_rectangle
create_split_profile split_extend_reason
split_misses_reason create_guided_split""".split()


# Every name R-18 slice 34 moved (the hole thread
# table: 2 functions, 2 tables).
MOVED_S34 = """_HOLE_THREAD_TABLE _HOLE_THREAD_CLASS_G
_hole_thread_class_clearance
hole_thread_cut_diameter""".split()


# Every name R-18 slice 35 moved (the guided Hole
# core helpers: 9 functions).
MOVED_S35 = """hole_points _hole_span _hole_cylinder
_hole_cut_tool _hole_drill_cone hole_tool_shape
hole_centre_volumes hole_removed_volume
create_guided_hole""".split()


# Every name R-18 slice 36 moved (the hole presets
# + multi-thickness visibility pair: 5 constants,
# 8 functions, 1 builtins table).
MOVED_S36 = """_HOLE_PRESET_PARAM_PATH
_HOLE_PRESET_PARAM_KEY _hole_preset_param_group
hole_presets_load hole_presets_save_all
hole_preset_get _HOLE_PRESET_SHOW_KEY
hole_presets_shown set_hole_presets_shown
_MULTI_THICKNESS_SHOW_KEY multi_thickness_shown
set_multi_thickness_shown
_HOLE_PRESET_BUILTINS""".split()


# Every name R-18 slice 37 moved (the profile /
# tool core helpers: 9 functions).
MOVED_S37 = """create_guided_pad pad_volume face_normal
sketch_regions region_edges create_shape_binder
tool_shape detect_operation
detect_operation_faces""".split()


# Every name R-18 slice 38 moved (the Loft / Sweep
# core helpers: 8 functions).
MOVED_S38 = """loft_profile_reason loft_delta_volume
create_guided_loft sweep_profile_reason
sweep_path_reason
sweep_spine_meets_profile_reason
sweep_delta_volume create_guided_sweep""".split()


# Every name R-18 slice 39 moved (the Fillet /
# Chamfer / Shell tangent-chain and closed-loop
# helpers: 8 functions).
MOVED_S39 = """_unit _edge_tangent_at
_is_subtractive_feature closed_loop_distinct
closed_loop_coincides tangent_chain_edges
_face_normal_at tangent_chain_faces""".split()


# Every name R-18 slice 40 moved (the Fillet /
# Chamfer / Shell face / base helpers and
# create functions: 11 functions).
MOVED_S40 = """enclosed_hollow_volume
full_round_for_face face_edges
fillet_edge_to_base fillet_face_to_base
chamfer_edge_to_base chamfer_face_to_base
shell_face_to_base create_guided_fillet
create_guided_chamfer
create_guided_shell""".split()


# Every name R-18 slice 41 moved (the S14 visibility
# helpers-first subset: 4 constants + 9 functions).
MOVED_S41 = """_VIS_HIDDEN_LAYER _VIS_NORMAL_LAYER
_VIS_LAYER_EXTENSION _VIS_CATEGORIES
geometry_visual_layer set_geometry_visual_layer
geometry_stable_id category_geo_ids
category_constraint_indices sketch_category_visible
sketch_visibility_state set_sketch_category_visible
set_constraint_category_visible""".split()


# Every name R-18 slice 42 moved (the edit-snapshot
# helpers-first subset + midplane pair: 15 functions).
MOVED_S42 = """feature_midplane write_side_type
_binder_profile_parts _profile_link_parts
_axis_snapshot_parts _hole_face_parts
stored_profile_link_broken sketch_consumers
flow_return_target _linksub_pair _link_pair
_link_sub_count _whole_sketch_link
_split_body_tool _friendly_type_name""".split()


# Every name R-18 slice 43 moved (the Gui command
# classes + _show_dialog: 19 classes + 1 function).
MOVED_S43 = """ApplyPackCommand ApplyAlternativeNavCommand
RevertToStockCommand _show_dialog
ApplyRibbonLayoutCommand RevertRibbonLayoutCommand
ApplyPieMenuPresetsCommand RevertPieMenuPresetsCommand
ApplySearchBarDefaultsCommand
RevertSearchBarDefaultsCommand
ToggleSelectionSwitchingCommand CommandPaletteCommand
WarmSearchBarCacheCommand SettingsCommand KeyMapCommand
ShowTaskStripCommand HideTaskStripCommand
ShowTimelineStripCommand HideTimelineStripCommand
ToggleComboViewCommand""".split()


# Every name R-18 slice 44 moved (the removed-volume
# trio + warn / scrub pair: 5 functions; the trio and
# the scrub delegate live in GuidedCore, the warn
# helper and the scrub implementation in the new
# Rollback leaf).
MOVED_S44 = """_warn_dangerous_swallow
_scrub_rollback_or_warn fillet_removed_volume
chamfer_removed_volume shell_removed_volume""".split()


def _top_level_defs(path):
    with open(path, encoding="utf-8") as fh:
        tree = _ast.parse(fh.read(), path)
    names = []
    for node in tree.body:
        if isinstance(node, (_ast.FunctionDef, _ast.ClassDef)):
            names.append(node.name)
        elif isinstance(node, _ast.Assign):
            for target in node.targets:
                if isinstance(target, _ast.Name):
                    names.append(target.id)
    return names


def _fresh_import_order(first, second):
    """Fresh FreeCADCmd interpreter: import ``first``, report
    whether ``second`` was pulled in, then import ``second`` and
    report shim identity.  Returns (ok, detail)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayCmd as Cmd\n"
        "import ModernDisplayPacks as Packs\n"
        "print('R18_IDENTITY', Cmd.apply_pack is Packs.apply_pack"
        " and Cmd.PACK_PARAMS is Packs.PACK_PARAMS"
        " and Cmd.apply_pack.__module__ == 'ModernDisplayPacks')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    # FreeCADCmd takes a script file; "-c" drops into its console.
    script = _os.path.join(home, "r18_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18_SECOND_LOADED True" in out
    identity = "R18_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s2(first, second):
    """Slice-2 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity plus live rebound-state delegation."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S2_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayCmd as Cmd\n"
        "import ModernDisplayDeleteGuard as DG\n"
        "DG._DELETE_DIALOG = object()\n"
        "print('R18S2_IDENTITY',"
        " Cmd.install_delete_guard is DG.install_delete_guard"
        " and Cmd._DELETE_GUARD_RECORDS is DG._DELETE_GUARD_RECORDS"
        " and Cmd._DELETE_DIALOG is DG._DELETE_DIALOG"
        " and Cmd.install_delete_guard.__module__"
        " == 'ModernDisplayDeleteGuard')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s2-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s2_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S2_SECOND_LOADED True" in out
    identity = "R18S2_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s3(first, second):
    """Slice-3 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity plus live rebound-state delegation."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S3_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayCmd as Cmd\n"
        "import ModernDisplaySelection as Sel\n"
        "Sel._SELECTION_OBSERVER = object()\n"
        "print('R18S3_IDENTITY',"
        " Cmd.classify_object is Sel.classify_object"
        " and Cmd.MODERN_COMMAND_ICONS is Sel.MODERN_COMMAND_ICONS"
        " and Cmd._SELECTION_OBSERVER is Sel._SELECTION_OBSERVER"
        " and Cmd.classify_object.__module__"
        " == 'ModernDisplaySelection')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s3-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s3_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S3_SECOND_LOADED True" in out
    identity = "R18S3_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s4(first, second):
    """Slice-4 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity.  GuidedCore-first must not pull Guided in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S4_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S4_IDENTITY',"
        " Guided.tool_shape_from_faces"
        " is Core.tool_shape_from_faces"
        " and Guided.uptoface_effective_length"
        " is Core.uptoface_effective_length"
        " and Guided.LOFT_GUIDE_UNAVAILABLE"
        " is Core.LOFT_GUIDE_UNAVAILABLE"
        " and Guided.tool_interval.__module__"
        " == 'ModernDisplayGuidedCore')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s4-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s4_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S4_SECOND_LOADED True" in out
    identity = "R18S4_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s5(first, second):
    """Slice-5 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the revolve core.  GuidedCore-first must
    not pull Guided in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S5_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S5_IDENTITY',"
        " Guided.resolve_axis is Core.resolve_axis"
        " and Guided.revolve_tool_shape"
        " is Core.revolve_tool_shape"
        " and Guided._detect_from_tool"
        " is Core._detect_from_tool"
        " and Guided.create_guided_revolution.__module__"
        " == 'ModernDisplayGuidedCore')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s5-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s5_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S5_SECOND_LOADED True" in out
    identity = "R18S5_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s6(first, second):
    """Slice-6 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the spline core.  SketchCore-first must
    not pull Sketch in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S6_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S6_IDENTITY',"
        " Sketch.fit_spline_curve is SCore.fit_spline_curve"
        " and Sketch.add_spline_fitpoint"
        " is SCore.add_spline_fitpoint"
        " and Sketch.SPLINE_HANDLE_FRAC"
        " is SCore.SPLINE_HANDLE_FRAC"
        " and Sketch.fit_spline_curve.__module__"
        " == 'ModernDisplaySketchCore')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s6-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s6_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S6_SECOND_LOADED True" in out
    identity = "R18S6_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s7(first, second):
    """Slice-7 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the contrast cluster.  SketchCore-first
    must not pull Sketch in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S7_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S7_IDENTITY',"
        " Sketch.contrast_ratio is SCore.contrast_ratio"
        " and Sketch.ensure_sketch_contrast"
        " is SCore.ensure_sketch_contrast"
        " and Sketch.SKETCH_CONTRAST_MINIMUM"
        " is SCore.SKETCH_CONTRAST_MINIMUM"
        " and Sketch.contrast_ratio.__module__"
        " == 'ModernDisplaySketchCore')\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s7-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s7_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S7_SECOND_LOADED True" in out
    identity = "R18S7_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s8(first, second):
    """Slice-8 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the core status cluster.  SketchCore-first
    must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S8_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S8_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S8_IDENTITY',"
        " Sketch.sketch_status is SCore.sketch_status"
        " and Sketch.apply_modern_sketch_defaults"
        " is SCore.apply_modern_sketch_defaults"
        " and Sketch.SKETCH_PARAM_GROUP"
        " is SCore.SKETCH_PARAM_GROUP"
        " and Sketch.sketch_status.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.set_slice.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'set_slice'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s8-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s8_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S8_SECOND_LOADED True" in out
    guided_loaded = "R18S8_GUIDED_LOADED True" in out
    identity = "R18S8_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s9(first, second):
    """Slice-9 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the dimension parse/spec cluster.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S9_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S9_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S9_IDENTITY',"
        " Sketch.parse_dimension_value"
        " is SCore.parse_dimension_value"
        " and Sketch.dimension_spec_for_pair"
        " is SCore.dimension_spec_for_pair"
        " and Sketch._constraint_for_spec"
        " is SCore._constraint_for_spec"
        " and Sketch.parse_dimension_value.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s9-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s9_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S9_SECOND_LOADED True" in out
    guided_loaded = "R18S9_GUIDED_LOADED True" in out
    identity = "R18S9_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s10(first, second):
    """Slice-10 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the dimension apply/edit/driving engine.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S10_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S10_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S10_IDENTITY',"
        " Sketch.apply_dimension is SCore.apply_dimension"
        " and Sketch.solver_state is SCore.solver_state"
        " and Sketch._DIMENSIONAL_TYPES"
        " is SCore._DIMENSIONAL_TYPES"
        " and Sketch.apply_dimension.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s10-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s10_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S10_SECOND_LOADED True" in out
    guided_loaded = "R18S10_GUIDED_LOADED True" in out
    identity = "R18S10_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s11(first, second):
    """Slice-11 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S10 modify cluster.  SketchCore-first
    must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S11_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S11_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S11_IDENTITY',"
        " Sketch.trim_edge is SCore.trim_edge"
        " and Sketch.extend_edge is SCore.extend_edge"
        " and Sketch.break_edge is SCore.break_edge"
        " and Sketch._s8_closest_point_on_shape"
        " is SCore._s8_closest_point_on_shape"
        " and Sketch.trim_edge.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore,"
        " 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s11-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s11_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S11_SECOND_LOADED True" in out
    guided_loaded = "R18S11_GUIDED_LOADED True" in out
    identity = "R18S11_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s12(first, second):
    """Slice-12 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S11 offset/fillet/chamfer cluster.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S12_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S12_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S12_IDENTITY',"
        " Sketch.chain_walk is SCore.chain_walk"
        " and Sketch.offset_chain is SCore.offset_chain"
        " and Sketch.fillet_corner is SCore.fillet_corner"
        " and Sketch.chamfer_corner is SCore.chamfer_corner"
        " and Sketch.chain_walk.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore,"
        " 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s12-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s12_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S12_SECOND_LOADED True" in out
    guided_loaded = "R18S12_GUIDED_LOADED True" in out
    identity = "R18S12_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s13(first, second):
    """Slice-13 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S12 mirror/patterns/move/scale/copy
    cluster.  SketchCore-first must not pull Sketch (or
    Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S13_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S13_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S13_IDENTITY',"
        " Sketch.mirror_geometries is SCore.mirror_geometries"
        " and Sketch.rectangular_pattern"
        " is SCore.rectangular_pattern"
        " and Sketch.circular_pattern is SCore.circular_pattern"
        " and Sketch.scale_geometries is SCore.scale_geometries"
        " and Sketch.mirror_geometries.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore,"
        " 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s13-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s13_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S13_SECOND_LOADED True" in out
    guided_loaded = "R18S13_GUIDED_LOADED True" in out
    identity = "R18S13_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s14(first, second):
    """Slice-14 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S7 constraint engine.  SketchCore-first
    must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S14_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S14_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S14_IDENTITY',"
        " Sketch.apply_modern_constraint"
        " is SCore.apply_modern_constraint"
        " and Sketch.modern_constraint_catalog"
        " is SCore.modern_constraint_catalog"
        " and Sketch.nearest_geo_ref is SCore.nearest_geo_ref"
        " and Sketch._S7_CENTER_TYPES"
        " is SCore._S7_CENTER_TYPES"
        " and Sketch.apply_modern_constraint.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore,"
        " 'sketch_in_edit')"
        " and Sketch._s14b_constraint_icon.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, '_s14b_constraint_icon'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s14-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s14_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S14_SECOND_LOADED True" in out
    guided_loaded = "R18S14_GUIDED_LOADED True" in out
    identity = "R18S14_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s15(first, second):
    """Slice-15 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S8 snap / inference engine.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S15_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S15_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S15_IDENTITY',"
        " Sketch.snap_candidates is SCore.snap_candidates"
        " and Sketch.apply_snap_inference"
        " is SCore.apply_snap_inference"
        " and Sketch.nearest_point_ref"
        " is SCore.nearest_point_ref"
        " and Sketch._S8_SNAP_RULE is SCore._S8_SNAP_RULE"
        " and Sketch.snap_candidates.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore,"
        " 'sketch_in_edit')"
        " and Sketch.snap_to_origin.__defaults__"
        " == (SCore.ORIGIN_SNAP_MM,))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s15-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s15_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S15_SECOND_LOADED True" in out
    guided_loaded = "R18S15_GUIDED_LOADED True" in out
    identity = "R18S15_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s16(first, second):
    """Slice-16 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S5 create cluster.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S16_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S16_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S16_IDENTITY',"
        " Sketch.add_ellipse is SCore.add_ellipse"
        " and Sketch.add_slot is SCore.add_slot"
        " and Sketch.add_polygon is SCore.add_polygon"
        " and Sketch.add_text is SCore.add_text"
        " and Sketch.add_ellipse.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore,"
        " 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s16-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s16_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S16_SECOND_LOADED True" in out
    guided_loaded = "R18S16_GUIDED_LOADED True" in out
    identity = "R18S16_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s17(first, second):
    """Slice-17 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S3 live-box values cluster.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S17_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S17_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S17_IDENTITY',"
        " Sketch.rect_3point_phase1_fields"
        " is SCore.rect_3point_phase1_fields"
        " and Sketch.rect_center_corner"
        " is SCore.rect_center_corner"
        " and Sketch.midline_end is SCore.midline_end"
        " and Sketch.midline_end.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.slice_active.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'slice_active'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s17-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s17_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S17_SECOND_LOADED True" in out
    guided_loaded = "R18S17_GUIDED_LOADED True" in out
    identity = "R18S17_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s18(first, second):
    """Slice-18 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the constraint grey-out cluster.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S18_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S18_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S18_IDENTITY',"
        " Sketch.constraint_applicable"
        " is SCore.constraint_applicable"
        " and Sketch.selection_refs_from_subelements"
        " is SCore.selection_refs_from_subelements"
        " and Sketch.constraint_greyout"
        " is SCore.constraint_greyout"
        " and Sketch.constraint_greyout.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.slice_active.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'slice_active'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s18-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s18_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S18_SECOND_LOADED True" in out
    guided_loaded = "R18S18_GUIDED_LOADED True" in out
    identity = "R18S18_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s19(first, second):
    """Slice-19 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the tangent-arc helpers.  SketchCore-first
    must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S19_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S19_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S19_IDENTITY',"
        " Sketch.tangent_arc_params"
        " is SCore.tangent_arc_params"
        " and Sketch.tangent_arc_start_dir"
        " is SCore.tangent_arc_start_dir"
        " and Sketch.add_tangent_arc_at"
        " is SCore.add_tangent_arc_at"
        " and Sketch.add_tangent_arc_at.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.finish_sketch.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'finish_sketch'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s19-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s19_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S19_SECOND_LOADED True" in out
    guided_loaded = "R18S19_GUIDED_LOADED True" in out
    identity = "R18S19_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s20(first, second):
    """Slice-20 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S3 create cluster.  SketchCore-first
    must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S20_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S20_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S20_IDENTITY',"
        " Sketch.snap_to_origin is SCore.snap_to_origin"
        " and Sketch.add_rectangle is SCore.add_rectangle"
        " and Sketch.add_midpoint_line"
        " is SCore.add_midpoint_line"
        " and Sketch.AXIS_SNAP_DEG is SCore.AXIS_SNAP_DEG"
        " and Sketch.add_rectangle.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.finish_sketch.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'finish_sketch'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s20-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s20_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S20_SECOND_LOADED True" in out
    guided_loaded = "R18S20_GUIDED_LOADED True" in out
    identity = "R18S20_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s21(first, second):
    """Slice-21 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S4 circles/arcs cluster.  SketchCore-
    first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S21_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S21_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S21_IDENTITY',"
        " Sketch.add_circle_center_diameter"
        " is SCore.add_circle_center_diameter"
        " and Sketch.add_arc_3point is SCore.add_arc_3point"
        " and Sketch.arc_center_sweep"
        " is SCore.arc_center_sweep"
        " and Sketch.add_circle_2tangent.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.set_slice.__module__"
        " == 'ModernDisplaySketch'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'set_slice')"
        " and not hasattr(SCore, 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s21-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s21_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S21_SECOND_LOADED True" in out
    guided_loaded = "R18S21_GUIDED_LOADED True" in out
    identity = "R18S21_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s22(first, second):
    """Slice-22 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S4 live-box values cluster.
    SketchCore-first must not pull Sketch (or Guided) in."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S22_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S22_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S22_IDENTITY',"
        " Sketch.circle_center_fields"
        " is SCore.circle_center_fields"
        " and Sketch.arc_tangent_fields"
        " is SCore.arc_tangent_fields"
        " and Sketch.tangent_arc_end is SCore.tangent_arc_end"
        " and Sketch.circle_2tangent_fields.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.set_slice.__module__"
        " == 'ModernDisplaySketch'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'set_slice')"
        " and not hasattr(SCore, 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s22-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s22_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S22_SECOND_LOADED True" in out
    guided_loaded = "R18S22_GUIDED_LOADED True" in out
    identity = "R18S22_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s23(first, second):
    """Slice-23 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the S8b assumption-log cluster.
    SketchCore-first must pull in the leaf assumptions
    module but not Sketch (or Guided)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S23_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S23_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "print('R18S23_LEAF_LOADED',"
        " 'ModernDisplayAssumptions' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "import ModernDisplayAssumptions as Assump\n"
        "print('R18S23_IDENTITY',"
        " Sketch.find_constraint_by_signature"
        " is SCore.find_constraint_by_signature"
        " and Sketch.revert_inference is SCore.revert_inference"
        " and Sketch.suppression_scope"
        " is SCore.suppression_scope"
        " and Sketch.S8B_LEVEL_LABELS is Assump.LEVEL_LABELS"
        " and SCore._Assumptions is Assump"
        " and Sketch.doc_suppress_rule.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.set_slice.__module__"
        " == 'ModernDisplaySketch'"
        " and Sketch.sketch_in_edit.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'set_slice')"
        " and not hasattr(SCore, 'sketch_in_edit'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s23-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s23_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S23_SECOND_LOADED True" in out
    guided_loaded = "R18S23_GUIDED_LOADED True" in out
    identity = "R18S23_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s24(first, second):
    """Slice-24 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the parameters / drag cluster.
    SketchCore-first must pull in the leaf parameters
    module but not Sketch (or Guided)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S24_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S24_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "print('R18S24_LEAF_LOADED',"
        " 'ModernDisplayParameters' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "import ModernDisplayParameters as Params\n"
        "print('R18S24_IDENTITY',"
        " Sketch.drag_live_values is SCore.drag_live_values"
        " and Sketch.bind_dimension_to_expression"
        " is SCore.bind_dimension_to_expression"
        " and Sketch.add_parameter is Params.add_parameter"
        " and SCore.add_parameter is Params.add_parameter"
        " and Sketch.PARAMETER_UNITS is Params.PARAMETER_UNITS"
        " and SCore._Parameters is Params"
        " and Sketch.drag_live_values.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.set_slice.__module__"
        " == 'ModernDisplaySketch'"
        " and Sketch.slice_active.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'set_slice')"
        " and not hasattr(SCore, 'slice_active'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s24-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s24_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S24_SECOND_LOADED True" in out
    guided_loaded = "R18S24_GUIDED_LOADED True" in out
    identity = "R18S24_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s25(first, second):
    """Slice-25 twin of _fresh_import_order: fresh FreeCADCmd
    interpreter, import ``first``, report whether ``second``
    was pulled in, then import ``second`` and report shim
    identity for the SK-H1 sketch-health cleanup cluster.
    SketchCore-first must pull in the leaf registry
    module but not Sketch (or Guided)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S25_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S25_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "print('R18S25_LEAF_LOADED',"
        " 'ModernDisplayRegistry' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "import ModernDisplayRegistry as Registry\n"
        "print('R18S25_IDENTITY',"
        " Sketch.cleanup_sketch is SCore.cleanup_sketch"
        " and Sketch.dimension_anchor"
        " is SCore.dimension_anchor"
        " and Sketch.sketch_health_enabled"
        " is SCore.sketch_health_enabled"
        " and Sketch._GEOMETRY_FREE_DOF"
        " is SCore._GEOMETRY_FREE_DOF"
        " and SCore._Registry is Registry"
        " and Sketch._Registry is Registry"
        " and Sketch.cleanup_sketch.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.set_slice.__module__"
        " == 'ModernDisplaySketch'"
        " and Sketch.slice_active.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'set_slice')"
        " and not hasattr(SCore, 'slice_active'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s25-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s25_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S25_SECOND_LOADED True" in out
    guided_loaded = "R18S25_GUIDED_LOADED True" in out
    identity = "R18S25_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))




def _fresh_import_order_s26(first, second):
    """Slice-26 twin of _fresh_import_order_s4: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    sketch helpers.  GuidedCore-first must pull in
    neither Guided nor Sketch."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S26_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S26_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S26_IDENTITY',"
        " Guided.find_sketches is Core.find_sketches"
        " and Guided.open_gap_geometries"
        " is Core.open_gap_geometries"
        " and Guided.origin_planes is Core.origin_planes"
        " and Guided.planar_faces is Core.planar_faces"
        " and Guided.find_sketches.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.route_click_to_sketch_region.__module__"
        " == 'ModernDisplayGuided'"
        " and Guided.create_sketch.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'route_click_to_sketch_region')"
        " and not hasattr(Core, 'create_sketch'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s26-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s26_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S26_SECOND_LOADED True" in out
    sketch_loaded = "R18S26_SKETCH_LOADED True" in out
    identity = "R18S26_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s27(first, second):
    """Slice-27 twin of _fresh_import_order_s26: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    document/Body helpers.  GuidedCore-first must pull
    in neither Guided nor Sketch."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S27_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S27_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S27_IDENTITY',"
        " Guided.ensure_document is Core.ensure_document"
        " and Guided.doc_is_live is Core.doc_is_live"
        " and Guided.snapshot_live_doc"
        " is Core.snapshot_live_doc"
        " and Guided.get_bodies is Core.get_bodies"
        " and Guided.feature_parent_body"
        " is Core.feature_parent_body"
        " and Guided.ensure_document.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.active_body.__module__"
        " == 'ModernDisplayGuided'"
        " and Guided.ensure_body.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'active_body')"
        " and not hasattr(Core, 'ensure_body')"
        " and not hasattr(Core, 'body_choice_ambiguous'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s27-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s27_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S27_SECOND_LOADED True" in out
    sketch_loaded = "R18S27_SKETCH_LOADED True" in out
    identity = "R18S27_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s28(first, second):
    """Slice-28 fresh FreeCADCmd interpreter: import
    ``first``, report whether ``second`` / Guided /
    GuidedCore was pulled in, then import ``second`` and
    report shim identity for plane_entries.  SketchCore-
    first must pull in GuidedCore (deliberate slice-28
    import) but neither Sketch nor Guided."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S28_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S28_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "print('R18S28_GUIDEDCORE_LOADED',"
        " 'ModernDisplayGuidedCore' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "import ModernDisplayGuidedCore as GCore\n"
        "print('R18S28_IDENTITY',"
        " Sketch.plane_entries is SCore.plane_entries"
        " and Sketch.plane_entries.__module__"
        " == 'ModernDisplaySketchCore'"
        " and SCore._GuidedCore is GCore"
        " and Sketch.set_slice.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'set_slice'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s28-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s28_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S28_SECOND_LOADED True" in out
    guided_loaded = "R18S28_GUIDED_LOADED True" in out
    guidedcore_loaded = "R18S28_GUIDEDCORE_LOADED True" in out
    identity = "R18S28_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded
            and guidedcore_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s "
        "guidedcore_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           guidedcore_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s29(first, second):
    """Slice-29 twin of _fresh_import_order_s26: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    close-gaps helper.  GuidedCore-first must pull in
    neither Guided nor Sketch (its new Sketcher import
    is App-level and pulls in neither)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S29_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S29_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S29_IDENTITY',"
        " Guided.close_gaps_by_coincidence"
        " is Core.close_gaps_by_coincidence"
        " and Guided.close_gaps_by_coincidence.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Core.Sketcher is not None"
        " and Guided.create_sketch.__module__"
        " == 'ModernDisplayGuided'"
        " and Guided.route_click_to_sketch_region.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'create_sketch')"
        " and not hasattr(Core, 'route_click_to_sketch_region'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s29-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s29_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S29_SECOND_LOADED True" in out
    sketch_loaded = "R18S29_SKETCH_LOADED True" in out
    identity = "R18S29_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s30(first, second):
    """Slice-30 twin of _fresh_import_order_s29: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    guided Pocket core helpers.  GuidedCore-first must
    pull in neither Guided nor Sketch (the Pocket
    cluster added no import)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S30_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S30_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S30_IDENTITY',"
        " Guided.pocket_params_for_interval"
        " is Core.pocket_params_for_interval"
        " and Guided.TWO_DIMENSIONS_UNAVAILABLE"
        " is Core.TWO_DIMENSIONS_UNAVAILABLE"
        " and Guided.two_lengths_refusal"
        " is Core.two_lengths_refusal"
        " and Guided.pocket_cut_interval"
        " is Core.pocket_cut_interval"
        " and Guided.pocket_tool_shape_faces"
        " is Core.pocket_tool_shape_faces"
        " and Guided.pocket_tool_shape"
        " is Core.pocket_tool_shape"
        " and Guided.pocket_removed_volume"
        " is Core.pocket_removed_volume"
        " and Guided.pocket_removed_volume_faces"
        " is Core.pocket_removed_volume_faces"
        " and Guided.create_guided_pocket"
        " is Core.create_guided_pocket"
        " and Core.create_guided_pocket.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s30-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s30_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S30_SECOND_LOADED True" in out
    sketch_loaded = "R18S30_SKETCH_LOADED True" in out
    identity = "R18S30_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s31(first, second):
    """Slice-31 twin of _fresh_import_order_s30: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    guided pattern / mirror core helpers.  GuidedCore-
    first must pull in neither Guided nor Sketch (the
    pattern / mirror cluster added no import)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S31_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S31_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S31_IDENTITY',"
        " Guided.pattern_delta_volume"
        " is Core.pattern_delta_volume"
        " and Guided.create_guided_linear_pattern"
        " is Core.create_guided_linear_pattern"
        " and Guided.create_guided_polar_pattern"
        " is Core.create_guided_polar_pattern"
        " and Guided.mirror_delta_volume"
        " is Core.mirror_delta_volume"
        " and Guided.create_guided_mirror"
        " is Core.create_guided_mirror"
        " and Core.create_guided_mirror.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s31-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s31_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S31_SECOND_LOADED True" in out
    sketch_loaded = "R18S31_SKETCH_LOADED True" in out
    identity = "R18S31_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s32(first, second):
    """Slice-32 twin of _fresh_import_order_s31: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    guided offset-plane helpers.  GuidedCore-first must
    pull in neither Guided nor Sketch (the offset-plane
    cluster added no import)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S32_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S32_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S32_IDENTITY',"
        " Guided.MM_PER_IN is Core.MM_PER_IN"
        " and Guided.offset_plane_offset_mm"
        " is Core.offset_plane_offset_mm"
        " and Guided.offset_plane_face_reason"
        " is Core.offset_plane_face_reason"
        " and Guided.create_guided_offset_plane"
        " is Core.create_guided_offset_plane"
        " and Core.create_guided_offset_plane.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second))
    home = _tempfile.mkdtemp(prefix="r18s32-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s32_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S32_SECOND_LOADED True" in out
    sketch_loaded = "R18S32_SKETCH_LOADED True" in out
    identity = "R18S32_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s33(first, second):
    """Slice-33 twin of _fresh_import_order_s32: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    guided split cluster.  GuidedCore-first must pull
    in neither Guided nor Sketch (the split cluster
    added no top-level import; its BOPTools import is
    lazy, inside split_preview_pieces)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S33_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S33_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S33_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.create_guided_split.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second, MOVED_S33))
    home = _tempfile.mkdtemp(prefix="r18s33-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s33_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S33_SECOND_LOADED True" in out
    sketch_loaded = "R18S33_SKETCH_LOADED True" in out
    identity = "R18S33_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s34(first, second):
    """Slice-34 twin of _fresh_import_order_s33: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    hole thread table.  GuidedCore-first must pull
    in neither Guided nor Sketch (the thread-table
    cluster added no import at all)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S34_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S34_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S34_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.hole_thread_cut_diameter.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second, MOVED_S34))
    home = _tempfile.mkdtemp(prefix="r18s34-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s34_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S34_SECOND_LOADED True" in out
    sketch_loaded = "R18S34_SKETCH_LOADED True" in out
    identity = "R18S34_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s35(first, second):
    """Slice-35 twin of _fresh_import_order_s34: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    Hole core helpers.  GuidedCore-first must pull
    in neither Guided nor Sketch (the Hole core added
    no top-level import; its math imports are lazy
    inner imports)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S35_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S35_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S35_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.create_guided_hole.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second, MOVED_S35))
    home = _tempfile.mkdtemp(prefix="r18s35-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s35_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S35_SECOND_LOADED True" in out
    sketch_loaded = "R18S35_SKETCH_LOADED True" in out
    identity = "R18S35_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s36(first, second):
    """Slice-36 twin of _fresh_import_order_s35: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    hole presets + multi-thickness pair.  GuidedCore-
    first must pull in neither Guided nor Sketch (the
    presets added no top-level import; their json
    imports are lazy inner imports)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S36_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S36_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S36_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.hole_presets_load.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second, MOVED_S36))
    home = _tempfile.mkdtemp(prefix="r18s36-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s36_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S36_SECOND_LOADED True" in out
    sketch_loaded = "R18S36_SKETCH_LOADED True" in out
    identity = "R18S36_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s37(first, second):
    """Slice-37 twin of _fresh_import_order_s36: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    profile / tool core helpers.  GuidedCore-first
    must pull in neither Guided nor Sketch (the
    cluster added no import at all)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S37_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S37_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S37_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.sketch_regions.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.route_click_to_sketch_region.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core,"
        " 'route_click_to_sketch_region'))\n"
        % (first, second, second, MOVED_S37))
    home = _tempfile.mkdtemp(prefix="r18s37-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s37_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S37_SECOND_LOADED True" in out
    sketch_loaded = "R18S37_SKETCH_LOADED True" in out
    identity = "R18S37_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s38(first, second):
    """Slice-38 twin of _fresh_import_order_s37: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    Loft / Sweep core helpers.  GuidedCore-first
    must pull in neither Guided nor Sketch (the
    cluster added no import at all)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S38_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S38_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S38_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.create_guided_loft.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second, MOVED_S38))
    home = _tempfile.mkdtemp(prefix="r18s38-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s38_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S38_SECOND_LOADED True" in out
    sketch_loaded = "R18S38_SKETCH_LOADED True" in out
    identity = "R18S38_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s39(first, second):
    """Slice-39 twin of _fresh_import_order_s38: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    tangent-chain / closed-loop helpers.  GuidedCore-
    first must pull in neither Guided nor Sketch (the
    cluster added no import at all)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S39_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S39_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S39_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.tangent_chain_edges.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second, MOVED_S39))
    home = _tempfile.mkdtemp(prefix="r18s39-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s39_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S39_SECOND_LOADED True" in out
    sketch_loaded = "R18S39_SKETCH_LOADED True" in out
    identity = "R18S39_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s40(first, second):
    """Slice-40 twin of _fresh_import_order_s39: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    face / base helpers and create functions.
    GuidedCore-first must pull in neither Guided nor
    Sketch (the cluster added no import at all)."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S40_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S40_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S40_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.face_edges.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature'))\n"
        % (first, second, second, MOVED_S40))
    home = _tempfile.mkdtemp(prefix="r18s40-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s40_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S40_SECOND_LOADED True" in out
    sketch_loaded = "R18S40_SKETCH_LOADED True" in out
    identity = "R18S40_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s41(first, second):
    """Slice-41 twin of _fresh_import_order_s28: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Guided) was pulled in, then
    import ``second`` and report shim identity for the
    S14 visibility helpers.  SketchCore-first must pull
    in GuidedCore (deliberate slice-28 import) but
    neither Sketch nor Guided; the guarded inner
    SketcherGui import is not attempted at import
    time, so it changes neither order."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S41_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S41_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "print('R18S41_GUIDEDCORE_LOADED',"
        " 'ModernDisplayGuidedCore' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplaySketch as Sketch\n"
        "import ModernDisplaySketchCore as SCore\n"
        "print('R18S41_IDENTITY',"
        " all(getattr(Sketch, n) is getattr(SCore, n)"
        " for n in %r)"
        " and SCore.set_geometry_visual_layer.__module__"
        " == 'ModernDisplaySketchCore'"
        " and Sketch.slice_active.__module__"
        " == 'ModernDisplaySketch'"
        " and not hasattr(SCore, 'slice_active')"
        " and not hasattr(SCore, 'set_slice'))\n"
        % (first, second, second, MOVED_S41))
    home = _tempfile.mkdtemp(prefix="r18s41-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s41_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S41_SECOND_LOADED True" in out
    guided_loaded = "R18S41_GUIDED_LOADED True" in out
    guidedcore_loaded = "R18S41_GUIDEDCORE_LOADED True" in out
    identity = "R18S41_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded
            and guidedcore_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s "
        "guidedcore_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           guidedcore_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))



def _fresh_import_order_s42(first, second):
    """Slice-42 twin of _fresh_import_order_s40: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Sketch) was pulled in, then
    import ``second`` and report shim identity for the
    edit-snapshot helpers and midplane pair.
    GuidedCore-first must pull in neither Guided nor
    Sketch (the cluster added no import at all), and
    the edit-snapshot remainder must stay in Guided."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S42_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S42_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "print('R18S42_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.feature_midplane.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature')"
        " and not hasattr(Core, 'LAST_GUIDED_EDIT_FALLBACK')"
        " and not hasattr(Core, '_GUIDED_EDIT_KIND'))\n"
        % (first, second, second, MOVED_S42))
    home = _tempfile.mkdtemp(prefix="r18s42-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s42_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S42_SECOND_LOADED True" in out
    sketch_loaded = "R18S42_SKETCH_LOADED True" in out
    identity = "R18S42_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not sketch_loaded), (
        "rc=%s second_loaded=%s sketch_loaded=%s identity=%s "
        "tail=%s"
        % (proc.returncode, second_loaded, sketch_loaded,
           identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s43(first, second):
    """Slice-43 twin of _fresh_import_order_s42: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` was pulled in, then import
    ``second`` and report shim identity for the
    command classes.  Commands-first must not pull
    Cmd in (Commands imports Packs / DeleteGuard /
    Selection directly, never Cmd); Cmd-first
    legitimately pulls Commands in through the shim."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S43_SECOND_LOADED', %r in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayCmd as Cmd\n"
        "import ModernDisplayCommands as Commands\n"
        "print('R18S43_IDENTITY',"
        " all(getattr(Cmd, n) is getattr(Commands, n)"
        " for n in %r)"
        " and Commands.ApplyPackCommand.__module__"
        " == 'ModernDisplayCommands'"
        " and Commands._show_dialog.__module__"
        " == 'ModernDisplayCommands'"
        " and not hasattr(Commands, 'PACK_NAME')"
        " and not hasattr(Commands, 'install_delete_guard'))\n"
        % (first, second, second, MOVED_S43))
    home = _tempfile.mkdtemp(prefix="r18s43-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s43_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S43_SECOND_LOADED True" in out
    identity = "R18S43_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded), (
        "rc=%s second_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


def _fresh_import_order_s44(first, second):
    """Slice-44 twin of _fresh_import_order_s42: fresh
    FreeCADCmd interpreter, import ``first``, report
    whether ``second`` (and Guided / PanelBase /
    Sketch) was pulled in, then import ``second`` and
    report shim identity for the removed-volume trio
    + warn / scrub pair.  GuidedCore-first must pull
    in the Rollback leaf but neither Guided, PanelBase
    nor Sketch (GuidedCore stays headless);
    Rollback-first must pull in none of GuidedCore,
    Guided, PanelBase or Sketch (the leaf imports App
    + Events only); PanelBase-first must pull in the
    leaf but not GuidedCore / Guided / Sketch;
    Guided-first legitimately pulls GuidedCore and
    the leaf in through the shim."""
    bindir = _os.path.dirname(_os.path.abspath(_sys.executable))
    freecadcmd = _os.path.join(bindir, "FreeCADCmd")
    if not _os.path.isfile(freecadcmd):
        return False, "no FreeCADCmd beside %s" % _sys.executable
    code = (
        "import sys\n"
        "import %s as First\n"
        "print('R18S44_SECOND_LOADED', %r in sys.modules)\n"
        "print('R18S44_GUIDED_LOADED',"
        " 'ModernDisplayGuided' in sys.modules)\n"
        "print('R18S44_PANELBASE_LOADED',"
        " 'ModernDisplayPanelBase' in sys.modules)\n"
        "print('R18S44_SKETCH_LOADED',"
        " 'ModernDisplaySketch' in sys.modules)\n"
        "print('R18S44_ROLLBACK_LOADED',"
        " 'ModernDisplayRollback' in sys.modules)\n"
        "import %s as Second\n"
        "import ModernDisplayGuided as Guided\n"
        "import ModernDisplayGuidedCore as Core\n"
        "import ModernDisplayRollback as Rollback\n"
        "import ModernDisplayPanelBase as PanelBase\n"
        "print('R18S44_IDENTITY',"
        " all(getattr(Guided, n) is getattr(Core, n)"
        " for n in %r)"
        " and Core.fillet_removed_volume.__module__"
        " == 'ModernDisplayGuidedCore'"
        " and Core._warn_dangerous_swallow"
        " is Rollback._warn_dangerous_swallow"
        " and Rollback.scrub_rollback_or_warn.__module__"
        " == 'ModernDisplayRollback'"
        " and Guided.edit_snapshot_for_feature.__module__"
        " == 'ModernDisplayGuided'"
        " and not hasattr(Core, 'edit_snapshot_for_feature')"
        " and not hasattr(Core, 'create_sketch'))\n"
        % (first, second, second, MOVED_S44))
    home = _tempfile.mkdtemp(prefix="r18s44-fresh-home-")
    env = dict(_os.environ)
    env["HOME"] = home
    script = _os.path.join(home, "r18s44_probe.py")
    with open(script, "w", encoding="utf-8") as fh:
        fh.write(code)
    try:
        proc = _subprocess.run(
            [freecadcmd, script], capture_output=True,
            text=True, env=env, timeout=180)
    except Exception as exc:
        return False, repr(exc)
    out = proc.stdout + proc.stderr
    second_loaded = "R18S44_SECOND_LOADED True" in out
    guided_loaded = "R18S44_GUIDED_LOADED True" in out
    panelbase_loaded = "R18S44_PANELBASE_LOADED True" in out
    sketch_loaded = "R18S44_SKETCH_LOADED True" in out
    rollback_loaded = "R18S44_ROLLBACK_LOADED True" in out
    identity = "R18S44_IDENTITY True" in out
    return (proc.returncode == 0 and identity
            and not second_loaded and not guided_loaded
            and (not panelbase_loaded
                 or first == "ModernDisplayPanelBase")
            and not sketch_loaded
            and rollback_loaded), (
        "rc=%s second_loaded=%s guided_loaded=%s "
        "panelbase_loaded=%s sketch_loaded=%s "
        "rollback_loaded=%s identity=%s tail=%s"
        % (proc.returncode, second_loaded, guided_loaded,
           panelbase_loaded, sketch_loaded,
           rollback_loaded, identity,
           out.strip().splitlines()[-3:] if out.strip() else []))


try:
    import ModernDisplayCmd as Cmd
    import ModernDisplayPacks as Packs

    check("r18_packs_module_imports",
          Packs.__name__ == "ModernDisplayPacks"
          and _os.path.basename(Packs.__file__)
          == "ModernDisplayPacks.py",
          Packs.__file__)

    # Representative old paths resolve to the same objects.
    for name in ("apply_pack", "revert_to_stock", "read_back",
                 "apply_ribbon_layout", "apply_piemenu_presets",
                 "apply_searchbar_defaults", "warm_searchbar_cache",
                 "PACK_PARAMS"):
        check("r18_identity_" + name,
              getattr(Cmd, name) is getattr(Packs, name))

    check("r18_all_moved_names_identity",
          len(MOVED) == 58
          and all(getattr(Cmd, n) is getattr(Packs, n)
                  for n in MOVED),
          "moved=%d" % len(MOVED))

    moved_funcs = [n for n in MOVED
                   if callable(getattr(Packs, n))]
    check("r18_moved_defs_live_in_packs",
          len(moved_funcs) == 46
          and all(getattr(Cmd, n).__module__
                  == "ModernDisplayPacks" for n in moved_funcs),
          "funcs=%d" % len(moved_funcs))

    cmd_defs = _top_level_defs(Cmd.__file__)
    check("r18_cmd_source_has_no_moved_defs",
          not [n for n in MOVED if n in cmd_defs],
          "leaked=%s" % [n for n in MOVED if n in cmd_defs])

    with open(Packs.__file__, encoding="utf-8") as fh:
        packs_tree = _ast.parse(fh.read(), Packs.__file__)
    packs_imports = []
    for node in _ast.walk(packs_tree):
        if isinstance(node, _ast.Import):
            packs_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            packs_imports.append(node.module)
    check("r18_packs_never_imports_cmd",
          "ModernDisplayCmd" not in packs_imports,
          "imports=%s" % sorted(set(packs_imports)))

    ok, detail = _fresh_import_order("ModernDisplayPacks",
                                     "ModernDisplayCmd")
    check("r18_fresh_packs_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order("ModernDisplayCmd",
                                     "ModernDisplayPacks")
    # Cmd-first legitimately pulls Packs in through the shim, so
    # for this order only identity + clean exit are required;
    # _fresh_import_order reports second_loaded in the detail.
    check("r18_fresh_cmd_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18_addon_dir_and_pack_cfg_resolve",
          Packs._addon_dir()
          == _os.path.dirname(_os.path.abspath(Packs.__file__))
          and _os.path.isfile(Packs.pack_cfg_path())
          and Cmd.pack_cfg_path() == Packs.pack_cfg_path(),
          Packs.pack_cfg_path())

    # Slice 43: the command classes moved to
    # ModernDisplayCommands behind the Cmd shim.
    check("r18_command_classes_stayed_in_cmd",
          Cmd.ApplyPackCommand.__module__
          == "ModernDisplayCommands"
          and Cmd.RevertToStockCommand.__module__
          == "ModernDisplayCommands"
          and Cmd.ToggleSelectionSwitchingCommand.__module__
          == "ModernDisplayCommands"
          and not hasattr(Packs, "ApplyPackCommand"))

    # Pack apply/revert round-trip on this throwaway HOME:
    # apply through the old Cmd path, revert through the new
    # Packs path, exact parameter state restored.
    before = Cmd.read_back()
    written = Cmd.apply_pack()
    during = Packs.read_back()
    changed = [k for k in before if before[k] != during[k]]
    check("r18_pack_apply_writes",
          written > 0 and len(changed) > 0
          and _os.path.isfile(Packs._backup_path()),
          "written=%s changed=%d" % (written, len(changed)))
    reverted = Packs.revert_to_stock()
    after = Cmd.read_back()
    check("r18_pack_revert_restores",
          reverted is True and after == before,
          "diff=%s" % [k for k in before
                       if before[k] != after[k]][:5])

    # --- R-18 slice 2: delete guard + toggles in DeleteGuard ---
    import ModernDisplayDeleteGuard as DG

    check("r18s2_deleteguard_module_imports",
          DG.__name__ == "ModernDisplayDeleteGuard"
          and _os.path.basename(DG.__file__)
          == "ModernDisplayDeleteGuard.py",
          DG.__file__)

    for name in ("install_delete_guard", "find_delete_dependents",
                 "delete_guard_enabled", "set_delete_guard",
                 "versions_enabled", "assembly_tools_enabled",
                 "confirm_key_enabled", "_DELETE_GUARD_RECORDS"):
        check("r18s2_identity_" + name,
              getattr(Cmd, name) is getattr(DG, name))

    check("r18s2_all_moved_names_identity",
          len(MOVED_S2) == 50
          and all(getattr(Cmd, n) is getattr(DG, n)
                  for n in MOVED_S2),
          "moved=%d" % len(MOVED_S2))

    moved_s2_funcs = [n for n in MOVED_S2
                      if callable(getattr(DG, n))]
    check("r18s2_moved_defs_live_in_deleteguard",
          len(moved_s2_funcs) == 46
          and all(getattr(Cmd, n).__module__
                  == "ModernDisplayDeleteGuard"
                  for n in moved_s2_funcs),
          "funcs=%d" % len(moved_s2_funcs))

    check("r18s2_cmd_source_has_no_moved_defs",
          not [n for n in MOVED_S2 if n in cmd_defs],
          "leaked=%s" % [n for n in MOVED_S2 if n in cmd_defs])

    with open(DG.__file__, encoding="utf-8") as fh:
        dg_tree = _ast.parse(fh.read(), DG.__file__)
    dg_imports = []
    for node in _ast.walk(dg_tree):
        if isinstance(node, _ast.Import):
            dg_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            dg_imports.append(node.module)
    check("r18s2_deleteguard_never_imports_cmd",
          "ModernDisplayCmd" not in dg_imports,
          "imports=%s" % sorted(set(dg_imports)))

    ok, detail = _fresh_import_order_s2(
        "ModernDisplayDeleteGuard", "ModernDisplayCmd")
    check("r18s2_fresh_deleteguard_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s2(
        "ModernDisplayCmd", "ModernDisplayDeleteGuard")
    # Cmd-first legitimately pulls DeleteGuard in through the
    # shim; only identity + clean exit are required here.
    check("r18s2_fresh_cmd_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    # Rebound state reads live through Cmd, never a frozen copy:
    # flip the dialog/pending state in DeleteGuard and read it
    # back through the old Cmd path, then restore exactly.
    _saved_dialog = DG._DELETE_DIALOG
    _saved_pending = DG._DELETE_GUARD_PENDING
    _sentinel = object()
    try:
        DG._DELETE_DIALOG = _sentinel
        DG._DELETE_GUARD_PENDING = not _saved_pending
        _live = (
            Cmd._DELETE_DIALOG is _sentinel
            and Cmd._DELETE_GUARD_PENDING is (not _saved_pending)
            and Cmd._DELETE_GUARD_OBSERVER
            is DG._DELETE_GUARD_OBSERVER
            and Cmd.delete_guard_installed()
            == DG.delete_guard_installed()
            and "_DELETE_DIALOG" in dir(Cmd))
    finally:
        DG._DELETE_DIALOG = _saved_dialog
        DG._DELETE_GUARD_PENDING = _saved_pending
    check("r18s2_rebound_state_reads_live",
          _live and Cmd._DELETE_DIALOG is _saved_dialog
          and Cmd._DELETE_GUARD_PENDING is _saved_pending)

    # The records dict is one shared object on both paths:
    # a record written through Cmd is seen (and removed)
    # through DeleteGuard, as the R-15 gate relies on.
    Cmd._DELETE_GUARD_RECORDS["r18s2-probe"] = _sentinel
    _shared = (DG._DELETE_GUARD_RECORDS.get("r18s2-probe")
               is _sentinel)
    del DG._DELETE_GUARD_RECORDS["r18s2-probe"]
    check("r18s2_records_dict_shared",
          _shared
          and "r18s2-probe" not in Cmd._DELETE_GUARD_RECORDS)

    check("r18s2_helpers_moved_with_cluster",
          all(getattr(Cmd, n) is getattr(DG, n)
              and getattr(DG, n).__module__
              == "ModernDisplayDeleteGuard"
              for n in ("_moderndisplay_param_group",
                        "_active_workbench_name",
                        "_visible_refusal"))
          and DG._moderndisplay_param_group() is not None)

    # The registry still names ModernDisplayCmd as the owning
    # module for every toggle; the moved getter/setter paths
    # (12 toggles) must resolve through the shim to the
    # DeleteGuard objects.
    import ModernDisplayRegistry as _Registry
    _moved_paths = []
    for _toggle in _Registry.TOGGLES:
        for _key in ("getter", "setter"):
            _mod, _fn = _toggle[_key]
            if _mod == "ModernDisplayCmd" and _fn in MOVED_S2:
                _moved_paths.append(_fn)
    check("r18s2_registry_toggle_paths_resolve",
          len(_moved_paths) == 24
          and all(getattr(Cmd, n) is getattr(DG, n)
                  for n in _moved_paths),
          "paths=%d" % len(_moved_paths))

    check("r18s2_staying_code_stayed_in_cmd",
          Cmd.ToggleComboViewCommand.__module__
          == "ModernDisplayCommands"
          and Cmd.SettingsCommand.__module__
          == "ModernDisplayCommands"
          and not hasattr(DG, "ToggleComboViewCommand")
          and not hasattr(DG, "classify_object"))

    # Toggle round-trip across the shim: flip through the old
    # Cmd path, read through the new DeleteGuard path, restore
    # through DeleteGuard, read back through Cmd.
    _original = Cmd.delete_guard_enabled()
    try:
        Cmd.set_delete_guard(not _original)
        _flipped = (DG.delete_guard_enabled()
                    == (not _original)
                    and Cmd.versions_enabled()
                    == DG.versions_enabled())
        DG.set_delete_guard(_original)
        _restored = Cmd.delete_guard_enabled() == _original
    finally:
        if DG.delete_guard_enabled() != _original:
            DG.set_delete_guard(_original)
    check("r18s2_toggle_round_trip_old_and_new_paths",
          _flipped and _restored,
          "original=%s" % _original)
    # --- R-18 slice 3: selection cluster in Selection ---------
    import ModernDisplaySelection as Sel

    check("r18s3_selection_module_imports",
          Sel.__name__ == "ModernDisplaySelection"
          and _os.path.basename(Sel.__file__)
          == "ModernDisplaySelection.py",
          Sel.__file__)

    for name in ("classify_object", "selection_switching_enabled",
                 "set_selection_switching", "instant3d_enabled",
                 "modern_command_icon", "install_selection_observer",
                 "selection_status_text",
                 "install_statusbar_observer"):
        check("r18s3_identity_" + name,
              getattr(Cmd, name) is getattr(Sel, name))

    check("r18s3_all_moved_names_identity",
          len(MOVED_S3) == 33
          and all(getattr(Cmd, n) is getattr(Sel, n)
                  for n in MOVED_S3),
          "moved=%d" % len(MOVED_S3))

    moved_s3_funcs = [n for n in MOVED_S3
                      if callable(getattr(Sel, n))]
    check("r18s3_moved_defs_live_in_selection",
          len(moved_s3_funcs) == 26
          and all(getattr(Cmd, n).__module__
                  == "ModernDisplaySelection"
                  for n in moved_s3_funcs),
          "funcs=%d" % len(moved_s3_funcs))

    check("r18s3_cmd_source_has_no_moved_defs",
          not [n for n in MOVED_S3 if n in cmd_defs],
          "leaked=%s" % [n for n in MOVED_S3 if n in cmd_defs])

    with open(Sel.__file__, encoding="utf-8") as fh:
        sel_tree = _ast.parse(fh.read(), Sel.__file__)
    sel_imports = []
    for node in _ast.walk(sel_tree):
        if isinstance(node, _ast.Import):
            sel_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            sel_imports.append(node.module)
    check("r18s3_selection_never_imports_cmd",
          "ModernDisplayCmd" not in sel_imports,
          "imports=%s" % sorted(set(sel_imports)))

    ok, detail = _fresh_import_order_s3(
        "ModernDisplaySelection", "ModernDisplayCmd")
    check("r18s3_fresh_selection_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s3(
        "ModernDisplayCmd", "ModernDisplaySelection")
    # Cmd-first legitimately pulls Selection in through the
    # shim; only identity + clean exit are required here.
    check("r18s3_fresh_cmd_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    # Rebound state reads live through Cmd, never a frozen
    # copy: flip all four state names in Selection and read
    # them back through the old Cmd path (the panel base
    # suspend/resume and the task strip read
    # Cmd._SELECTION_OBSERVER this way), then restore exactly.
    _saved_state = {n: getattr(Sel, n) for n in
                    ("_SELECTION_OBSERVER", "_DRAG_MANAGER",
                     "_STATUSBAR_OBSERVER", "_STATUSBAR_TIMER")}
    _sentinel = object()
    try:
        for _n in _saved_state:
            setattr(Sel, _n, _sentinel)
        _live = (
            all(getattr(Cmd, n) is _sentinel
                for n in _saved_state)
            and Cmd.selection_observer_installed()
            == Sel.selection_observer_installed()
            and Cmd.drag_manager_installed()
            == Sel.drag_manager_installed()
            and Cmd.statusbar_observer_installed()
            == Sel.statusbar_observer_installed()
            and "_SELECTION_OBSERVER" in dir(Cmd)
            and "_STATUSBAR_TIMER" in dir(Cmd))
    finally:
        for _n, _v in _saved_state.items():
            setattr(Sel, _n, _v)
    check("r18s3_rebound_state_reads_live",
          _live and all(getattr(Cmd, n) is _saved_state[n]
                        for n in _saved_state))

    # The never-rebound tables are one shared object on both
    # paths: a probe entry written through Cmd is seen (and
    # removed) through Selection.
    Cmd.MODERN_COMMAND_ICONS["r18s3-probe"] = "probe-icon"
    _shared = (Sel.MODERN_COMMAND_ICONS.get("r18s3-probe")
               == "probe-icon"
               and Cmd._SUBELEMENT_KINDS is Sel._SUBELEMENT_KINDS
               and Cmd.SURFACE_TYPEIDS is Sel.SURFACE_TYPEIDS)
    del Sel.MODERN_COMMAND_ICONS["r18s3-probe"]
    check("r18s3_tables_shared",
          _shared
          and "r18s3-probe" not in Cmd.MODERN_COMMAND_ICONS)

    # The shared helpers Selection imports are the defining
    # modules' objects, not copies.
    check("r18s3_shared_helpers_resolve",
          Sel._moderndisplay_param_group
          is DG._moderndisplay_param_group
          and Sel._active_workbench_name
          is DG._active_workbench_name
          and Sel.assembly_tools_enabled
          is DG.assembly_tools_enabled
          and Sel._param_has is Packs._param_has)

    # The registry still names ModernDisplayCmd as the owning
    # module for every toggle; the moved getter/setter paths
    # (selection switching, Instant3D, status readout) must
    # resolve through the shim to the Selection objects.
    _moved_s3_paths = []
    for _toggle in _Registry.TOGGLES:
        for _key in ("getter", "setter"):
            _mod, _fn = _toggle[_key]
            if _mod == "ModernDisplayCmd" and _fn in MOVED_S3:
                _moved_s3_paths.append(_fn)
    check("r18s3_registry_toggle_paths_resolve",
          len(_moved_s3_paths) == 6
          and all(getattr(Cmd, n) is getattr(Sel, n)
                  for n in _moved_s3_paths),
          "paths=%d" % len(_moved_s3_paths))

    check("r18s3_staying_code_stayed_in_cmd",
          Cmd.ToggleComboViewCommand.__module__
          == "ModernDisplayCommands"
          and Cmd.SettingsCommand.__module__
          == "ModernDisplayCommands"
          and Cmd.ToggleSelectionSwitchingCommand.__module__
          == "ModernDisplayCommands"
          and not hasattr(Sel, "ToggleComboViewCommand")
          and not hasattr(Sel, "ApplyPackCommand"))

    # Pure helpers agree on both paths.
    class _FakeObj:
        def __init__(self, tid):
            self.TypeId = tid
    check("r18s3_classify_and_status_text_pure",
          Cmd.classify_object(_FakeObj("Sketcher::SketchObject"))
          == "SketcherWorkbench"
          and Sel.classify_object(
              _FakeObj("PartDesign::Body"))
          == "PartDesignWorkbench"
          and Cmd.selection_switch_target(
              _FakeObj("App::Part")) is None
          and Cmd.selection_status_text([]) == ""
          and Sel.selection_status_text([]) == "")

    # Toggle round-trip across the shim: flip Instant3D
    # through the old Cmd path, read through the new
    # Selection path, restore through Selection, read back
    # through Cmd.
    _original = Cmd.instant3d_enabled()
    try:
        Cmd.set_instant3d(not _original)
        _flipped = (Sel.instant3d_enabled()
                    == (not _original)
                    and Cmd.status_readout_enabled()
                    == Sel.status_readout_enabled())
        Sel.set_instant3d(_original)
        _restored = Cmd.instant3d_enabled() == _original
    finally:
        if Sel.instant3d_enabled() != _original:
            Sel.set_instant3d(_original)
    check("r18s3_toggle_round_trip_old_and_new_paths",
          _flipped and _restored,
          "original=%s" % _original)
    # --- R-18 slice 4: Guided F12/F8/F7 cluster in GuidedCore -
    import ModernDisplayGuided as Guided
    import ModernDisplayGuidedCore as Core

    check("r18s4_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in ("tool_shape_from_faces",
                 "loft_profiles_order_reason",
                 "sweep_edge_meets_profile_reason",
                 "uptoface_effective_length",
                 "uptofirst_effective_length",
                 "bind_feature_to_expression",
                 "LOFT_GUIDE_UNAVAILABLE",
                 "_feature_path_value"):
        check("r18s4_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s4_all_moved_names_identity",
          len(MOVED_S4) == 28
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S4),
          "moved=%d" % len(MOVED_S4))

    # 18 functions are defined in GuidedCore; the three
    # parameter aliases are the leaf's own functions.
    import ModernDisplayParameters as _Parameters
    _defined_s4 = [n for n in MOVED_S4
                   if callable(getattr(Core, n))
                   and getattr(Core, n).__module__
                   == "ModernDisplayGuidedCore"]
    check("r18s4_moved_defs_live_in_guidedcore",
          len(_defined_s4) == 18
          and Core._invalid_object_names
          is _Parameters.invalid_object_names
          and Core._feature_path_value
          is _Parameters.property_path_value
          and Core._feature_set_path_value
          is _Parameters.set_property_path_value,
          "defined=%d" % len(_defined_s4))

    guided_defs = _top_level_defs(Guided.__file__)
    check("r18s4_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S4 if n in guided_defs],
          "leaked=%s" % [n for n in MOVED_S4
                         if n in guided_defs])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree = _ast.parse(fh.read(), Core.__file__)
    core_imports = []
    for node in _ast.walk(core_tree):
        if isinstance(node, _ast.Import):
            core_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports.append(node.module)
    check("r18s4_guidedcore_never_imports_guided",
          "ModernDisplayGuided" not in core_imports
          and sorted(set(core_imports))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports)))

    ok, detail = _fresh_import_order_s4(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s4_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s4(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s4_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s4_helpers_moved_with_cluster",
          Guided.profile_faces is Core.profile_faces
          and Core.profile_faces.__module__
          == "ModernDisplayGuidedCore"
          and Guided.tool_interval is Core.tool_interval
          and Guided.tool_shape_from_faces
          is Core.tool_shape_from_faces
          and Core.tool_interval.__module__
          == "ModernDisplayGuidedCore"
          and Core.tool_shape_from_faces([], None, 5.0) is None
          # The moved functions resolve their shared helpers in
          # GuidedCore globals (a same-named parameter masked
          # profile_faces in the first audit; SH-15 caught it).
          and Core.sweep_edge_meets_profile_reason.__globals__[
              "profile_faces"] is Core.profile_faces
          and Core.first_face_distance.__globals__[
              "tool_shape_from_faces"]
          is Core.tool_shape_from_faces)

    check("r18s4_staying_code_stayed_in_guided",
          Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.ensure_body.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "GuidedExtrudePanel"))

    check("r18s4_parameter_aliases_resolve_to_leaf",
          Guided._feature_path_value
          is _Parameters.property_path_value
          and Guided._invalid_object_names
          is _Parameters.invalid_object_names
          and Core._Parameters is _Parameters)

    # Pure helpers agree on both paths.
    check("r18s4_pure_helpers_agree",
          Guided.tool_interval(10.0, 4.0, "TwoLengths",
                               False, False) == (-4.0, 10.0)
          and Core.tool_interval(10.0, 0.0, "Length",
                                 True, False) == (-10.0, 0.0)
          and Guided.loft_condition_refusal("Connected") is None
          and Core.loft_condition_refusal("Tangent")
          == Core.LOFT_CONDITION_UNAVAILABLE % "Tangent"
          and Guided.unbind_feature(None, "Length") is None
          and Core.unbind_feature(None, "Length") is None)

    # Extent geometry on both paths: a target face at z=10
    # above a z=0 profile is 10 mm up, whichever module
    # computes it.
    import Part as _Part
    _box = _Part.makeBox(10.0, 10.0, 10.0)
    _top = [f for f in _box.Faces
            if abs(f.CenterOfMass.z - 10.0) < 1e-6][0]
    _origin = App.Vector(0.0, 0.0, 0.0)
    _normal = App.Vector(0.0, 0.0, 1.0)
    check("r18s4_uptoface_geometry_agrees",
          abs(Guided.uptoface_distance(_origin, _normal, _top)
              - 10.0) < 1e-6
          and Core.uptoface_effective_length(
              _origin, _normal, _top) == (10.0, False, True)
          and Guided.uptoface_target_refusal(
              _top, _origin, _normal) is None)

    # First-face probe: the prism from a 5x5 profile in the
    # z=0 plane meets the box top at z=10 (the staying
    # tool_shape path and the moved first_face_distance share
    # the moved tool_shape_from_faces).
    _profile = _Part.Face(_Part.makePolygon([
        App.Vector(1.0, 1.0, 0.0), App.Vector(6.0, 1.0, 0.0),
        App.Vector(6.0, 6.0, 0.0), App.Vector(1.0, 6.0, 0.0),
        App.Vector(1.0, 1.0, 0.0)]))
    _first = Core.first_face_distance(
        _box, [_profile], _origin, _normal)
    check("r18s4_first_face_distance_agrees",
          _first is not None and abs(_first - 10.0) < 1e-6
          and Guided.first_face_distance(
              _box, [_profile], _origin, _normal) == _first
          and Guided.uptofirst_effective_length(
              _box, [_profile], _origin, _normal, False)
          == (10.0, False, True),
          "first=%s" % _first)
    # --- R-18 slice 5: Piece 2 revolve core in GuidedCore --
    for name in ("resolve_axis", "axis_candidates",
                 "axis_refusal_reason", "revolve_tool_shape",
                 "detect_operation_revolve",
                 "profile_crosses_axis",
                 "create_guided_revolution", "_base_shape"):
        check("r18s5_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s5_all_moved_names_identity",
          len(MOVED_S5) == 16
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S5),
          "moved=%d" % len(MOVED_S5))

    _defined_s5 = [n for n in MOVED_S5
                   if callable(getattr(Core, n))
                   and getattr(Core, n).__module__
                   == "ModernDisplayGuidedCore"]
    check("r18s5_moved_defs_live_in_guidedcore",
          len(_defined_s5) == 16,
          "defined=%d" % len(_defined_s5))

    check("r18s5_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S5 if n in guided_defs],
          "leaked=%s" % [n for n in MOVED_S5
                         if n in guided_defs])

    check("r18s5_guidedcore_never_imports_guided",
          "ModernDisplayGuided" not in core_imports
          and sorted(set(core_imports))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports)))

    ok, detail = _fresh_import_order_s5(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s5_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s5(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s5_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s5_helpers_moved_with_cluster",
          Guided._base_shape is Core._base_shape
          and Guided._detect_from_tool is Core._detect_from_tool
          and Core._base_shape.__module__
          == "ModernDisplayGuidedCore"
          # The moved detectors resolve the shared helpers in
          # GuidedCore globals (the slice-4 profile_faces
          # lesson: pin the resolution, not just identity).
          and Core.detect_operation_revolve.__globals__[
              "_detect_from_tool"] is Core._detect_from_tool
          and Core._detect_from_tool.__globals__[
              "_base_shape"] is Core._base_shape
          and Core.revolve_tool_shape.__globals__[
              "profile_faces"] is Core.profile_faces
          and Core.profile_crosses_axis.__globals__[
              "resolve_axis"] is Core.resolve_axis)

    check("r18s5_staying_code_stayed_in_guided",
          Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.ensure_body.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "route_click_to_sketch_region"))

    # Pure helpers agree on both paths.
    check("r18s5_pure_helpers_agree",
          Guided.revolve_angle_intervals(90.0) == [(0.0, 90.0)]
          and Core.revolve_angle_intervals(
              90.0, 30.0, "?TwoAngles", True)
          == [(0.0, -90.0), (30.0, 0.0)]
          and Guided.revolve_angle_intervals(
              180.0, 0.0, "Angle", False, True)
          == [(-90.0, 90.0)]
          and Core._norm_axis_ref(("obj", ["V_Axis"]))
          == ("obj", "V_Axis")
          and Guided._norm_axis_ref(None) is None
          and Core.resolve_axis(None) is None
          and Guided.axis_label(None) == "Select"
          and Core.axis_refusal_reason(None, None) is None)

    # Revolve geometry on both paths: a 3x10 profile at
    # x=2..5 revolved 360 about the sketch V axis is a tube
    # of volume pi*(5^2-2^2)*10, whichever module builds it.
    import math as _math
    _doc5 = App.newDocument("R18S5")
    try:
        _body5 = _doc5.addObject("PartDesign::Body", "Body")
        _sk5 = _doc5.addObject("Sketcher::SketchObject",
                               "Sketch")
        _body5.addObject(_sk5)
        for _p1, _p2 in (((2.0, 0.0), (5.0, 0.0)),
                         ((5.0, 0.0), (5.0, 10.0)),
                         ((5.0, 10.0), (2.0, 10.0)),
                         ((2.0, 10.0), (2.0, 0.0))):
            _sk5.addGeometry(_Part.LineSegment(
                App.Vector(_p1[0], _p1[1], 0.0),
                App.Vector(_p2[0], _p2[1], 0.0)), False)
        _doc5.recompute()
        _expected5 = _math.pi * (25.0 - 4.0) * 10.0
        _tool5 = Core.revolve_tool_shape(
            _sk5, None, (_sk5, "V_Axis"), 360.0)
        _tool5g = Guided.revolve_tool_shape(
            _sk5, None, (_sk5, "V_Axis"), 360.0)
        check("r18s5_revolve_geometry_agrees",
              _tool5 is not None
              and abs(_tool5.Volume - _expected5) < 1e-6
              and _tool5g is not None
              and abs(_tool5g.Volume - _expected5) < 1e-6
              and Core.profile_crosses_axis(
                  _sk5, None, (_sk5, "V_Axis")) is False
              and Guided.detect_operation_revolve(
                  _body5, _sk5, None, (_sk5, "V_Axis"), 360.0)
              == "NewBody",
              "vol=%s expected=%s"
              % (getattr(_tool5, "Volume", None), _expected5))

        _cands5 = Core.axis_candidates(_doc5, _body5, _sk5)
        _labels5 = [label for label, _ref in _cands5]
        check("r18s5_axis_candidates_and_refusal_agree",
              "Sketch H axis" in _labels5
              and "Sketch V axis" in _labels5
              and "Body X axis" in _labels5
              and Guided.axis_label(
                  (_sk5, "V_Axis"), _doc5, _body5, _sk5)
              == "Sketch V axis"
              and Core.axis_refusal_reason(
                  (_sk5, "N_Axis"), _sk5) is not None
              and Guided.axis_refusal_reason(
                  (_sk5, "V_Axis"), _sk5) is None,
              "labels=%s" % _labels5)

        _rev5 = Core.create_guided_revolution(
            _doc5, _body5, _sk5, (_sk5, "V_Axis"), 360.0)
        check("r18s5_create_guided_revolution_builds",
              _rev5.TypeId == "PartDesign::Revolution"
              and abs(float(_rev5.Angle) - 360.0) < 1e-9
              and _rev5.Shape is not None
              and not _rev5.Shape.isNull()
              and abs(_rev5.Shape.Volume - _expected5) < 1e-6,
              "vol=%s" % getattr(_rev5.Shape, "Volume", None))
    finally:
        App.closeDocument(_doc5.Name)

    # The shared three-way rule on both paths: overlapping
    # tool cuts, face-touching tool joins, disjoint tool is
    # a new body.
    class _FakeTip5:
        def __init__(self, shape):
            self.Shape = shape

    class _FakeBody5:
        def __init__(self, shape):
            self.Tip = _FakeTip5(shape)

    _base5 = _FakeBody5(_Part.makeBox(10.0, 10.0, 10.0))
    check("r18s5_detect_from_tool_agrees",
          Core._detect_from_tool(
              _base5,
              _Part.makeBox(5.0, 5.0, 5.0,
                            App.Vector(2.0, 2.0, 2.0)),
              None) == "Cut"
          and Guided._detect_from_tool(
              _base5,
              _Part.makeBox(5.0, 5.0, 5.0,
                            App.Vector(10.0, 0.0, 0.0)),
              None) == "Join"
          and Core._detect_from_tool(
              _base5,
              _Part.makeBox(5.0, 5.0, 5.0,
                            App.Vector(20.0, 0.0, 0.0)),
              None) == "NewBody"
          and abs(Guided._base_shape(_base5, None).Volume
                  - 1000.0) < 1e-6)
    # --- R-18 slice 6: S6 spline core in SketchCore -------
    import ModernDisplaySketch as Sketch
    import ModernDisplaySketchCore as SCore

    check("r18s6_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("fit_spline_curve", "control_spline_curve",
                 "spline_natural_tangents",
                 "spline_handle_points_fitpoint",
                 "spline_passes_through", "add_spline_fitpoint",
                 "rebuild_spline_controlpoint",
                 "SPLINE_HANDLE_FRAC"):
        check("r18s6_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s6_all_moved_names_identity",
          len(MOVED_S6) == 14
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S6),
          "moved=%d" % len(MOVED_S6))

    _defined_s6 = [n for n in MOVED_S6
                   if callable(getattr(SCore, n))
                   and getattr(SCore, n).__module__
                   == "ModernDisplaySketchCore"]
    check("r18s6_moved_defs_live_in_sketchcore",
          len(_defined_s6) == 12,
          "defined=%d" % len(_defined_s6))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s6_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S6 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S6
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s6_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s6(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s6_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s6(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s6_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s6_helpers_resolve_in_sketchcore_globals",
          Sketch._spline_points_ok is SCore._spline_points_ok
          and Sketch._add_spline_origin
          is SCore._add_spline_origin
          and SCore.fit_spline_curve.__globals__[
              "_spline_points_ok"] is SCore._spline_points_ok
          and SCore.add_spline_fitpoint.__globals__[
              "fit_spline_curve"] is SCore.fit_spline_curve
          and SCore.add_spline_fitpoint.__globals__[
              "_add_spline_origin"] is SCore._add_spline_origin
          and SCore.rebuild_spline_fitpoint.__globals__[
              "add_spline_fitpoint"]
          is SCore.add_spline_fitpoint
          and SCore.spline_handle_points_fitpoint.__globals__[
              "spline_natural_tangents"]
          is SCore.spline_natural_tangents)

    # Slice 8 moved sketch_status on into SketchCore; the
    # staying witness is now set_slice (Gui global; the
    # plane_entries witness moved in slice 28).
    check("r18s6_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "ModernSplineCommand"))

    # Pure helpers agree on both paths.
    _pts6 = [App.Vector(0.0, 0.0, 0.0),
             App.Vector(10.0, 10.0, 0.0),
             App.Vector(20.0, 0.0, 0.0),
             App.Vector(30.0, 10.0, 0.0)]
    _handles6 = SCore.spline_handle_points_controlpoint(_pts6)
    check("r18s6_pure_helpers_agree",
          Sketch._spline_points_ok(_pts6) is not None
          and SCore._spline_points_ok(_pts6[:1]) is None
          and Sketch._spline_points_ok(
              [_pts6[0], _pts6[0]]) is None
          and _handles6 is not None
          and abs(_handles6["start"][1].x - 16.0) < 1e-9
          and abs(_handles6["start"][1].y - 16.0) < 1e-9
          and Sketch.spline_handle_points_controlpoint(
              _pts6)["end"][1].sub(
                  _handles6["end"][1]).Length < 1e-9
          and SCore.spline_natural_tangents(_pts6) is not None
          and Sketch.spline_handle_points_fitpoint(
              _pts6) is not None)

    # Spline geometry on both paths: the fit-point curve
    # passes through every fit point; the control-point
    # curve starts/ends on its end poles.
    _fit6 = SCore.fit_spline_curve(_pts6)
    _fit6s = Sketch.fit_spline_curve(_pts6)
    _ctl6 = SCore.control_spline_curve(_pts6)
    check("r18s6_spline_geometry_agrees",
          _fit6 is not None
          and SCore.spline_passes_through(_fit6, _pts6)
          and _fit6s is not None
          and Sketch.spline_passes_through(_fit6s, _pts6)
          and _ctl6 is not None
          and _ctl6.value(_ctl6.FirstParameter).sub(
              _pts6[0]).Length < 1e-6
          and _ctl6.value(_ctl6.LastParameter).sub(
              _pts6[-1]).Length < 1e-6
          and Sketch.control_spline_curve(_pts6) is not None)

    # Add + rebuild in a real sketch, both paths.
    _doc6 = App.newDocument("R18S6")
    try:
        _sk6 = _doc6.addObject("Sketcher::SketchObject",
                               "Sketch")
        _rec6 = SCore.add_spline_fitpoint(_sk6, _pts6)
        _geo6 = _rec6["geo"] if _rec6 else None
        _rec6b = (Sketch.rebuild_spline_fitpoint(
            _sk6, _geo6, _pts6) if _geo6 is not None else None)
        _rec6c = SCore.add_spline_controlpoint(_sk6, _pts6)
        check("r18s6_add_and_rebuild_build",
              _rec6 is not None
              and _rec6["kind"] == "fit-point"
              and _rec6b is not None
              and _rec6b["kind"] == "fit-point"
              and _rec6c is not None
              and _rec6c["kind"] == "control-point"
              and len(_sk6.Geometry) == 2,
              "geos=%s" % len(_sk6.Geometry))
    finally:
        App.closeDocument(_doc6.Name)

    # --- R-18 slice 7: HX-1 contrast cluster in SketchCore -
    check("r18s7_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("contrast_ratio", "canvas_backgrounds",
                 "contrasting_rgb", "color_contrasts_canvas",
                 "apply_sketch_edit_contrast",
                 "restore_sketch_edit_contrast",
                 "ensure_sketch_contrast",
                 "SKETCH_CONTRAST_MINIMUM"):
        check("r18s7_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s7_all_moved_names_identity",
          len(MOVED_S7) == 15
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S7),
          "moved=%d" % len(MOVED_S7))

    _defined_s7 = [n for n in MOVED_S7
                   if callable(getattr(SCore, n))
                   and getattr(SCore, n).__module__
                   == "ModernDisplaySketchCore"]
    check("r18s7_moved_defs_live_in_sketchcore",
          len(_defined_s7) == 11,
          "defined=%d" % len(_defined_s7))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s7_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S7 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S7
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s7_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s7(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s7_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s7(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s7_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s7_helpers_resolve_in_sketchcore_globals",
          Sketch._packed_to_rgb is SCore._packed_to_rgb
          and Sketch._relative_luminance
          is SCore._relative_luminance
          and SCore.contrast_ratio.__globals__[
              "_relative_luminance"]
          is SCore._relative_luminance
          and SCore.canvas_backgrounds.__globals__[
              "_packed_to_rgb"] is SCore._packed_to_rgb
          and SCore.apply_sketch_edit_contrast.__globals__[
              "canvas_backgrounds"] is SCore.canvas_backgrounds
          and SCore.ensure_visible_sketch_contrast.__globals__[
              "ensure_sketch_contrast"]
          is SCore.ensure_sketch_contrast)

    # Slice 8 moved the defaults apply/restore and the
    # status readout on into SketchCore; set_slice is
    # the staying witness (Gui global; plane_entries
    # moved in slice 28).
    check("r18s7_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and Sketch.apply_modern_sketch_defaults.__module__
          == "ModernDisplaySketchCore"
          and Sketch.restore_sketch_defaults.__module__
          == "ModernDisplaySketchCore"
          and Sketch.sketch_status.__module__
          == "ModernDisplaySketchCore")

    # Pure contrast maths agree on both paths.
    check("r18s7_pure_helpers_agree",
          SCore._packed_to_rgb(0xFFFFFFFF) == (1.0, 1.0, 1.0)
          and Sketch._packed_to_rgb(0x000000FF) == (0.0, 0.0, 0.0)
          and SCore._rgb_to_packed((1.0, 0.0, 0.5)) == 0xFF0080FF
          and Sketch._rgb_to_packed(
              SCore._packed_to_rgb(0x123456FF)) == 0x123456FF
          and abs(SCore._relative_luminance((0.0, 0.0, 0.0)))
          < 1e-12
          and abs(Sketch._relative_luminance((1.0, 1.0, 1.0))
                  - 1.0) < 1e-9
          and abs(SCore.contrast_ratio((0.0, 0.0, 0.0),
                                       (1.0, 1.0, 1.0))
                  - 21.0) < 1e-6
          and abs(Sketch.contrast_ratio((1.0, 1.0, 1.0),
                                        (1.0, 1.0, 1.0))
                  - 1.0) < 1e-9
          and SCore.contrasting_rgb([(1.0, 1.0, 1.0)])
          == (0.0, 0.0, 0.0)
          and Sketch.contrasting_rgb([(0.0, 0.0, 0.0)])
          == (1.0, 1.0, 1.0)
          and SCore.color_contrasts_canvas(
              (0.0, 0.0, 0.0), [(1.0, 1.0, 1.0)])
          and not Sketch.color_contrasts_canvas(
              (1.0, 1.0, 1.0), [(1.0, 1.0, 1.0)]))

    _bgs7 = SCore.canvas_backgrounds()
    check("r18s7_canvas_backgrounds_agree",
          _bgs7 == Sketch.canvas_backgrounds()
          and len(_bgs7) >= 1
          and all(len(bg) == 3
                  and all(0.0 <= c <= 1.0 for c in bg)
                  for bg in _bgs7),
          "backgrounds=%r" % (_bgs7,))

    # Deterministic white canvas on this throwaway HOME:
    # apply overrides the invisible white edit colour,
    # restore puts the exact packed value back, and the
    # per-sketch ensure recolours a white-on-white fake.
    _grp7 = App.ParamGet(SCore.VIEW_PARAM_GROUP)
    _saved7 = {
        "BackgroundColor": _grp7.GetUnsigned(
            "BackgroundColor", 3940932863),
        "Gradient": _grp7.GetBool("Gradient", True),
        "EditedEdgeColor": _grp7.GetUnsigned(
            "EditedEdgeColor", 0xFFFFFFFF),
        "EditedVertexColor": _grp7.GetUnsigned(
            "EditedVertexColor", 0xFFFFFFFF),
        "FullyConstraintElementColor": _grp7.GetUnsigned(
            "FullyConstraintElementColor", 0x80D0A0FF),
        "ConstructionColor": _grp7.GetUnsigned(
            "ConstructionColor", 0x0000DCFF),
    }
    try:
        _grp7.SetUnsigned("BackgroundColor", 0xFFFFFFFF)
        _grp7.SetBool("Gradient", False)
        _grp7.SetUnsigned("EditedEdgeColor", 0xFFFFFFFF)
        _grp7.SetUnsigned("EditedVertexColor", 0x000000FF)
        _grp7.SetUnsigned("FullyConstraintElementColor",
                          0x000000FF)
        _grp7.SetUnsigned("ConstructionColor", 0x000000FF)
        _prev7 = SCore.apply_sketch_edit_contrast()
        _edited7 = _grp7.GetUnsigned("EditedEdgeColor",
                                     0xFFFFFFFF)
        _restored7 = Sketch.restore_sketch_edit_contrast(_prev7)
        check("r18s7_apply_restore_roundtrip",
              _prev7 == {"EditedEdgeColor": 0xFFFFFFFF}
              and _edited7 != 0xFFFFFFFF
              and SCore.color_contrasts_canvas(
                  SCore._packed_to_rgb(_edited7),
                  [(1.0, 1.0, 1.0)])
              and _restored7
              and _grp7.GetUnsigned("EditedEdgeColor", 0)
              == 0xFFFFFFFF
              and not SCore.restore_sketch_edit_contrast({}),
              "prev=%r edited=%r" % (_prev7, _edited7))

        class _FakeVObj7(object):
            pass

        class _FakeSketch7(object):
            def __init__(self):
                self.ViewObject = _FakeVObj7()
                self.ViewObject.LineColor = (1.0, 1.0, 1.0)
                self.ViewObject.PointColor = (1.0, 1.0, 1.0)
                self.ViewObject.AutoColor = True
                self.ViewObject.Visibility = True

            def isDerivedFrom(self, kind):
                return kind == "Sketcher::SketchObject"

        _fake7 = _FakeSketch7()
        _changed7 = SCore.ensure_sketch_contrast(_fake7)
        _fake7b = _FakeSketch7()
        _fake7b.ViewObject.LineColor = (0.0, 0.0, 0.0)
        _fake7b.ViewObject.PointColor = (0.0, 0.0, 0.0)
        check("r18s7_ensure_contrast_agrees",
              _changed7
              and _fake7.ViewObject.AutoColor is False
              and SCore.color_contrasts_canvas(
                  tuple(_fake7.ViewObject.LineColor)[:3],
                  [(1.0, 1.0, 1.0)])
              and SCore.color_contrasts_canvas(
                  tuple(_fake7.ViewObject.PointColor)[:3],
                  [(1.0, 1.0, 1.0)])
              and not Sketch.ensure_sketch_contrast(_fake7b)
              and _fake7b.ViewObject.AutoColor is True)
        _fake7c = _FakeSketch7()
        _fake7d = _FakeSketch7()
        _fake7d.ViewObject.Visibility = False
        check("r18s7_ensure_visible_agrees",
              Sketch.ensure_visible_sketch_contrast(
                  [_fake7c, _fake7d, None]) == 1
              and SCore.ensure_visible_sketch_contrast([]) == 0
              and SCore.ensure_visible_sketch_contrast(None) == 0)
    finally:
        _grp7.SetUnsigned("BackgroundColor",
                          _saved7["BackgroundColor"])
        _grp7.SetBool("Gradient", _saved7["Gradient"])
        for _param7 in ("EditedEdgeColor", "EditedVertexColor",
                        "FullyConstraintElementColor",
                        "ConstructionColor"):
            _grp7.SetUnsigned(_param7, _saved7[_param7])

    # --- R-18 slice 8: core status/plane/grid+snap -------
    check("r18s8_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("sketch_status", "resolve_plane_pick",
                 "hit_test_plane_pick", "snap_params",
                 "set_snap", "apply_modern_sketch_defaults",
                 "restore_sketch_defaults",
                 "SKETCH_PARAM_GROUP"):
        check("r18s8_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s8_all_moved_names_identity",
          len(MOVED_S8) == 22
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S8),
          "moved=%d" % len(MOVED_S8))

    _defined_s8 = [n for n in MOVED_S8
                   if callable(getattr(SCore, n))
                   and getattr(SCore, n).__module__
                   == "ModernDisplaySketchCore"]
    check("r18s8_moved_defs_live_in_sketchcore",
          len(_defined_s8) == 17,
          "defined=%d" % len(_defined_s8))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s8_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S8 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S8
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s8_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s8(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s8_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s8(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s8_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s8_helpers_resolve_in_sketchcore_globals",
          SCore.sketch_summary.__globals__["sketch_status"]
          is SCore.sketch_status
          and SCore.resolve_plane_pick.__globals__[
              "is_origin_plane"] is SCore.is_origin_plane
          and SCore.resolve_plane_pick.__globals__[
              "planar_face_support"]
          is SCore.planar_face_support
          and SCore.hit_test_plane_pick.__globals__[
              "_origin_plane_hit"] is SCore._origin_plane_hit
          and SCore.hit_test_plane_pick.__globals__[
              "_planar_face_hit"] is SCore._planar_face_hit
          and SCore.snap_checkbox_state.__globals__[
              "snap_params"] is SCore.snap_params
          and SCore.apply_modern_sketch_defaults.__globals__[
              "apply_sketch_edit_contrast"]
          is SCore.apply_sketch_edit_contrast
          and SCore.apply_modern_sketch_defaults.__globals__[
              "ensure_sketch_contrast"]
          is SCore.ensure_sketch_contrast
          and SCore.restore_sketch_defaults.__globals__[
              "restore_sketch_edit_contrast"]
          is SCore.restore_sketch_edit_contrast)

    check("r18s8_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch")

    # Pure plane helpers agree on both paths.
    _hit8 = SCore.ray_plane_hit(
        App.Vector(1.0, 2.0, 10.0), App.Vector(0.0, 0.0, -1.0),
        App.Vector(0.0, 0.0, 0.0), App.Vector(0.0, 0.0, 1.0))
    check("r18s8_pure_helpers_agree",
          _hit8 is not None and abs(_hit8[0] - 10.0) < 1e-9
          and _hit8[1].sub(App.Vector(1.0, 2.0, 0.0)).Length
          < 1e-9
          and Sketch.ray_plane_hit(
              App.Vector(0.0, 0.0, 10.0),
              App.Vector(1.0, 0.0, 0.0),
              App.Vector(0.0, 0.0, 0.0),
              App.Vector(0.0, 0.0, 1.0)) is None
          and SCore.ray_plane_hit(
              App.Vector(0.0, 0.0, 10.0),
              App.Vector(0.0, 0.0, 1.0),
              App.Vector(0.0, 0.0, 0.0),
              App.Vector(0.0, 0.0, 1.0)) is None
          and not SCore.is_origin_plane(None)
          and not Sketch.is_origin_plane(object())
          and SCore.planar_face_support(None, "Face1") is None
          and Sketch.planar_face_support(object(), "Edge1")
          is None
          and SCore.resolve_plane_pick(None, "") is None
          and SCore.ORIGIN_PLANE_ROLES
          == ("XY_Plane", "XZ_Plane", "YZ_Plane")
          and Sketch.DATUM_PLANE_SIZE == 62.0)

    class _FakeStatus8(object):
        FullyConstrained = True
        DoF = 0
        Geometry = [1, 2]
        Constraints = [1]

        def solve(self):
            return 0

    class _FakeBroken8(object):
        def solve(self):
            raise RuntimeError("no solver")

    _sum8 = SCore.sketch_summary(_FakeStatus8())
    _sum8b = Sketch.sketch_summary(_FakeBroken8())
    check("r18s8_status_and_summary_agree",
          SCore.sketch_status(_FakeStatus8())
          == ("Constrained", 0, 0)
          and Sketch.sketch_status(_FakeStatus8())
          == ("Constrained", 0, 0)
          and _sum8["status"] == "Constrained"
          and _sum8["geometry"] == 2
          and _sum8["constraints"] == 1
          and _sum8["error"] is None
          and _sum8b["status"] == "Unknown"
          and _sum8b["error"] == "no solver")

    class _FakePlane8(object):
        Role = "XY_Plane"
        Placement = App.Placement()

        def isDerivedFrom(self, kind):
            return kind == "App::Plane"

    _plane8 = _FakePlane8()
    _pick8 = SCore.hit_test_plane_pick(
        [("XY", (_plane8, ""))],
        App.Vector(35.0, 35.0, 10.0),
        App.Vector(0.0, 0.0, -1.0))
    check("r18s8_plane_pick_and_hit_test_agree",
          SCore.is_origin_plane(_plane8)
          and Sketch.resolve_plane_pick(_plane8, "Face9")
          == (_plane8, "")
          and _pick8 is not None and _pick8[0] == "XY"
          and _pick8[2].sub(
              App.Vector(35.0, 35.0, 0.0)).Length < 1e-9
          and Sketch.hit_test_plane_pick(
              [("XY", (_plane8, ""))],
              App.Vector(0.0, 0.0, 10.0),
              App.Vector(0.0, 0.0, -1.0)) is None
          and SCore.hit_test_plane_pick(
              [], App.Vector(0.0, 0.0, 10.0),
              App.Vector(0.0, 0.0, -1.0)) is None)

    # Snap params round-trip on this throwaway HOME.
    _sgrp8 = App.ParamGet(SCore.SKETCH_PARAM_GROUP)
    _saved_snap8 = (_sgrp8.GetBool("Snap", True),
                    _sgrp8.GetBool("SnapToGrid", False))
    try:
        _off8 = Sketch.set_snap(False)
        _off_state8 = (SCore.snap_params(),
                       SCore.snap_checkbox_state())
        _on8 = SCore.set_snap(True)
        check("r18s8_snap_params_roundtrip",
              _off8 == (False, False)
              and _off_state8 == ((False, False), False)
              and _on8 == (True, True)
              and Sketch.snap_params() == (True, True)
              and Sketch.snap_checkbox_state() is True
              and SCore.sketcher_params() is not None)
    finally:
        _sgrp8.SetBool("Snap", _saved_snap8[0])
        _sgrp8.SetBool("SnapToGrid", _saved_snap8[1])

    class _FakeGridVObj8(object):
        ShowGrid = False

    class _FakeGrid8(object):
        def __init__(self):
            self.ViewObject = _FakeGridVObj8()

    _grid8 = _FakeGrid8()
    check("r18s8_grid_visibility_agrees",
          SCore.grid_visible(_grid8) is False
          and Sketch.set_grid_visible(_grid8, True)
          and SCore.grid_visible(_grid8) is True
          and SCore.grid_visible(None) is None
          and not Sketch.set_grid_visible(None, True))

    # Session defaults apply/restore round-trip: white
    # canvas, SnapToGrid off, grid hidden, white edit edge.
    _vgrp8 = App.ParamGet(SCore.VIEW_PARAM_GROUP)
    _saved8 = {
        "BackgroundColor": _vgrp8.GetUnsigned(
            "BackgroundColor", 3940932863),
        "Gradient": _vgrp8.GetBool("Gradient", True),
        "EditedEdgeColor": _vgrp8.GetUnsigned(
            "EditedEdgeColor", 0xFFFFFFFF),
        "EditedVertexColor": _vgrp8.GetUnsigned(
            "EditedVertexColor", 0xFFFFFFFF),
        "FullyConstraintElementColor": _vgrp8.GetUnsigned(
            "FullyConstraintElementColor", 0x80D0A0FF),
        "ConstructionColor": _vgrp8.GetUnsigned(
            "ConstructionColor", 0x0000DCFF),
    }
    _saved_snap8b = (_sgrp8.GetBool("Snap", True),
                     _sgrp8.GetBool("SnapToGrid", False))

    class _FakeDefaultsVObj8(object):
        ShowGrid = False
        LineColor = (0.0, 0.0, 0.0)
        PointColor = (0.0, 0.0, 0.0)
        AutoColor = True
        Visibility = True

    class _FakeDefaults8(object):
        def __init__(self):
            self.ViewObject = _FakeDefaultsVObj8()

        def isDerivedFrom(self, kind):
            return kind == "Sketcher::SketchObject"

    try:
        _vgrp8.SetUnsigned("BackgroundColor", 0xFFFFFFFF)
        _vgrp8.SetBool("Gradient", False)
        _vgrp8.SetUnsigned("EditedEdgeColor", 0xFFFFFFFF)
        _vgrp8.SetUnsigned("EditedVertexColor", 0x000000FF)
        _vgrp8.SetUnsigned("FullyConstraintElementColor",
                           0x000000FF)
        _vgrp8.SetUnsigned("ConstructionColor", 0x000000FF)
        _sgrp8.SetBool("Snap", True)
        _sgrp8.SetBool("SnapToGrid", False)
        _fake8 = _FakeDefaults8()
        _prev8 = SCore.apply_modern_sketch_defaults(_fake8)
        _applied8 = (
            _sgrp8.GetBool("SnapToGrid", False),
            _fake8.ViewObject.ShowGrid,
            _vgrp8.GetUnsigned("EditedEdgeColor", 0))
        _restored8 = Sketch.restore_sketch_defaults(
            _prev8, False)
        check("r18s8_defaults_apply_restore_roundtrip",
              _prev8["snap"] is True
              and _prev8["snap_to_grid"] is False
              and _prev8["show_grid"] is False
              and _prev8["edit_colors"]
              == {"EditedEdgeColor": 0xFFFFFFFF}
              and _applied8[0] is True
              and _applied8[1] is True
              and _applied8[2] != 0xFFFFFFFF
              and _restored8
              and _sgrp8.GetBool("SnapToGrid", True) is False
              and _vgrp8.GetUnsigned("EditedEdgeColor", 0)
              == 0xFFFFFFFF,
              "prev=%r applied=%r" % (_prev8, _applied8))
        _fake8b = _FakeDefaults8()
        _prev8b = Sketch.apply_modern_sketch_defaults(_fake8b)
        _restored8b = SCore.restore_sketch_defaults(
            _prev8b, True)
        check("r18s8_defaults_touched_snap_persists",
              _restored8b
              and _sgrp8.GetBool("SnapToGrid", False) is True
              and _vgrp8.GetUnsigned("EditedEdgeColor", 0)
              == 0xFFFFFFFF
              and SCore.restore_sketch_defaults(
                  None, False) is False)
    finally:
        _vgrp8.SetUnsigned("BackgroundColor",
                           _saved8["BackgroundColor"])
        _vgrp8.SetBool("Gradient", _saved8["Gradient"])
        for _param8 in ("EditedEdgeColor", "EditedVertexColor",
                        "FullyConstraintElementColor",
                        "ConstructionColor"):
            _vgrp8.SetUnsigned(_param8, _saved8[_param8])
        _sgrp8.SetBool("Snap", _saved_snap8b[0])
        _sgrp8.SetBool("SnapToGrid", _saved_snap8b[1])



    # --- R-18 slice 9: dimension parse/spec in SketchCore --
    check("r18s9_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("parse_dimension_value", "parse_angle_value",
                 "format_dimension_value",
                 "dimension_spec_for_edge",
                 "dimension_spec_for_pair",
                 "spec_measured_value",
                 "_constraint_for_spec",
                 "_parse_signed_value"):
        check("r18s9_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s9_all_moved_names_identity",
          len(MOVED_S9) == 11
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S9),
          "moved=%d" % len(MOVED_S9))

    _defined_s9 = [n for n in MOVED_S9
                   if callable(getattr(SCore, n))
                   and getattr(SCore, n).__module__
                   == "ModernDisplaySketchCore"]
    check("r18s9_moved_defs_live_in_sketchcore",
          len(_defined_s9) == 11,
          "defined=%d" % len(_defined_s9))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s9_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S9 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S9
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s9_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s9(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s9_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s9(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s9_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s9_helpers_resolve_in_sketchcore_globals",
          SCore.dimension_spec_for_pair.__globals__[
              "_geo_type"] is SCore._geo_type
          and SCore.spec_measured_value.__globals__[
              "_point_of_ref"] is SCore._point_of_ref
          and SCore.parse_dimension_value.__globals__[
              "_math"].__name__ == "math"
          and SCore._constraint_for_spec.__globals__[
              "_math"].__name__ == "math"
          and Sketch._point_of_ref is SCore._point_of_ref
          and Sketch._geo_type is SCore._geo_type)

    check("r18s9_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    # Typed-value parsing agrees on both paths, including
    # the rejections (zero / negative / unparsable) and the
    # signed displacement parser that allows them.
    check("r18s9_parse_helpers_agree",
          SCore.parse_dimension_value("50.8 mm") == 50.8
          and abs(Sketch.parse_dimension_value("2 in") - 50.8)
          < 1e-9
          and SCore.parse_dimension_value("-5") is None
          and Sketch.parse_dimension_value("0") is None
          and SCore.parse_dimension_value("abc") is None
          and SCore.parse_dimension_value(None) is None
          and SCore._parse_signed_value("-5 mm") == -5.0
          and Sketch._parse_signed_value("0") == 0.0
          and SCore.parse_angle_value("45 deg") == 45.0
          and Sketch.parse_angle_value("45") == 45.0
          and SCore.parse_angle_value("360") is None
          and SCore.parse_angle_value("0") is None)

    check("r18s9_format_helpers_agree",
          SCore.format_dimension_value(50.8) == "50.8000 mm"
          and Sketch.format_dimension_value(45.0, "deg")
          == "45.00 deg"
          and SCore.format_dimension_value(3, "count") == "3"
          and Sketch.format_dimension_value(1.5, "factor")
          == "1.5"
          and SCore.format_dimension_value("hi", "text")
          == "hi")

    # Specs + measured values on a real sketch, both paths:
    # 30-40-50 line, horizontal line, radius-10 circle.
    _doc9 = App.newDocument("R18S9")
    try:
        _sk9 = _doc9.addObject("Sketcher::SketchObject",
                               "Sketch")
        _l9 = _sk9.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(30.0, 40.0, 0.0)),
            False)
        _h9 = _sk9.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(10.0, 0.0, 0.0)),
            False)
        _c9 = _sk9.addGeometry(
            _Part.Circle(App.Vector(50.0, 50.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 10.0),
            False)
        _edge9 = SCore.dimension_spec_for_edge(_sk9, _l9)
        _circ9 = Sketch.dimension_spec_for_edge(_sk9, _c9)
        _pt9 = SCore.dimension_spec_for_point(_sk9, _l9, 2)
        check("r18s9_spec_and_measured_agree",
              _edge9 == {"kind": "distance",
                         "refs": [(_l9, 1), (_l9, 2)],
                         "unit": "mm", "label": "Length"}
              and SCore.spec_measured_value(_sk9, _edge9)
              == (50.0, "mm")
              and _circ9["kind"] == "diameter"
              and Sketch.spec_measured_value(_sk9, _circ9)
              == (20.0, "mm")
              and _pt9["label"] == "Distance from origin"
              and SCore.spec_measured_value(_sk9, _pt9)
              == (50.0, "mm")
              and SCore.spec_measured_value(
                  _sk9, {"kind": "distance_x",
                         "refs": [(_l9, 1), (_l9, 2)],
                         "unit": "mm"}) == (30.0, "mm")
              and SCore.dimension_spec_for_edge(_sk9, 99)
              is None
              and SCore.spec_measured_value(_sk9, None)
              == (None, "mm"))

        _ang9 = SCore.dimension_spec_for_pair(
            _sk9, _edge9,
            Sketch.dimension_spec_for_edge(_sk9, _h9))
        _ang9_val = SCore.spec_measured_value(_sk9, _ang9)
        _ptl9 = Sketch.dimension_spec_for_pair(
            _sk9, _pt9,
            SCore.dimension_spec_for_edge(_sk9, _h9))
        check("r18s9_pair_specs_agree",
              _ang9["kind"] == "angle"
              and _ang9["unit"] == "deg"
              and abs(_ang9_val[0] - 53.13010235415599)
              < 1e-9
              and _ptl9["kind"] == "distance"
              and SCore.spec_measured_value(_sk9, _ptl9)
              == (40.0, "mm")
              and SCore.dimension_spec_for_pair(
                  _sk9, _edge9, _edge9) is None
              and Sketch.dimension_spec_for_pair(
                  _sk9, None, _edge9) is None)

        _con9 = SCore._constraint_for_spec(_edge9, 50.0)
        _con9b = Sketch._constraint_for_spec(_circ9, 20.0)
        _con9c = SCore._constraint_for_spec(_ang9, 45.0)
        check("r18s9_constraint_for_spec_agrees",
              _con9 is not None and _con9.Type == "Distance"
              and abs(float(_con9.Value) - 50.0) < 1e-9
              and _con9b is not None
              and _con9b.Type == "Diameter"
              and abs(float(_con9b.Value) - 20.0) < 1e-9
              and _con9c is not None
              and _con9c.Type == "Angle"
              and abs(float(_con9c.Value) - 0.7853981633974483)
              < 1e-9
              and SCore._constraint_for_spec(
                  {"kind": "nope", "refs": []}, 1.0) is None)
    finally:
        App.closeDocument(_doc9.Name)

    # --- R-18 slice 10: dimension engine in SketchCore ---
    check("r18s10_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("apply_dimension", "edit_dimension",
                 "dimension_current_value", "solver_state",
                 "check_dimension_overconstrains",
                 "set_dimension_driving",
                 "toggle_dimension_driving",
                 "_DIMENSIONAL_TYPES"):
        check("r18s10_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s10_all_moved_names_identity",
          len(MOVED_S10) == 22
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S10),
          "moved=%d" % len(MOVED_S10))

    _defined_s10 = [n for n in MOVED_S10
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s10_moved_defs_live_in_sketchcore",
          len(_defined_s10) == 14,
          "defined=%d" % len(_defined_s10))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s10_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S10 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S10
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s10_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s10(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s10_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s10(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s10_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s10_helpers_resolve_in_sketchcore_globals",
          SCore.apply_dimension.__globals__[
              "_constraint_for_spec"]
          is SCore._constraint_for_spec
          and SCore.check_dimension_overconstrains.__globals__[
              "spec_measured_value"]
          is SCore.spec_measured_value
          and SCore._describe_constraint.__globals__[
              "format_dimension_value"]
          is SCore.format_dimension_value
          and SCore.edit_dimension.__globals__["App"] is App
          and SCore.solver_state.__globals__[
              "_SOLVE_ERROR"] == -1
          and SCore.set_dimension_driving.__globals__[
              "_DIMENSIONAL_TYPES"]
          is SCore._DIMENSIONAL_TYPES)

    check("r18s10_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    check("r18s10_constants_agree",
          (SCore._SOLVE_OK, SCore._SOLVE_ERROR,
           SCore._SOLVE_REDUNDANT, SCore._SOLVE_CONFLICTING,
           SCore._SOLVE_OVERCONSTRAINED,
           SCore._SOLVE_MALFORMED,
           SCore._SOLVE_INVALID_GEOMETRY)
          == (0, -1, -2, -3, -4, -5, -6)
          and Sketch._SOLVE_OK == 0
          and SCore._DIMENSIONAL_TYPES
          == ("Distance", "DistanceX", "DistanceY",
              "Diameter", "Radius", "Angle"))

    # Apply/edit/driving on a real sketch, both paths:
    # 30-40-50 line, driven to 60, then a driven twin.
    _doc10 = App.newDocument("R18S10")
    try:
        _sk10 = _doc10.addObject("Sketcher::SketchObject",
                                 "Sketch")
        _l10 = _sk10.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(30.0, 40.0, 0.0)),
            False)
        _spec10 = SCore.dimension_spec_for_edge(_sk10, _l10)
        _idx10 = SCore.apply_dimension(_sk10, _spec10, 50.0)
        _cur10 = Sketch.dimension_current_value(_sk10, _idx10)
        _edit10 = Sketch.edit_dimension(_sk10, _idx10, 60.0)
        check("r18s10_apply_and_edit_agree",
              _idx10 == 0
              and _cur10 == (50.0, "mm")
              and _edit10 == (60.0, "mm")
              and SCore.dimension_current_value(
                  _sk10, _idx10) == (60.0, "mm")
              and Sketch.dimensional_constraint_indices(_sk10)
              == [_idx10]
              and SCore.all_dimensional_constraint_indices(
                  _sk10) == [_idx10]
              and Sketch.dimension_is_driving(_sk10, _idx10)
              is True)

        _state10 = SCore.solver_state(_sk10)
        _red10 = Sketch.check_dimension_overconstrains(
            _sk10, _spec10, 60.0)
        _conf10 = SCore.check_dimension_overconstrains(
            _sk10, _spec10, 70.0)
        check("r18s10_solver_state_and_overconstrain_agree",
              _state10 == (0, set(), set())
              and Sketch.solver_state(_sk10) == _state10
              and _red10["verdict"] == "redundant"
              and abs(_red10["measured"][0] - 60.0) < 1e-9
              and _conf10["verdict"] == "conflicting"
              and _conf10["other"] == [_idx10]
              and len(_sk10.Constraints) == 1)

        _didx10 = Sketch.apply_dimension_driven(
            _sk10, _spec10, 60.0)
        _edit_driven10 = None
        try:
            SCore.edit_dimension(_sk10, _didx10, 70.0)
        except ValueError as _exc10:
            _edit_driven10 = str(_exc10)
        _set10 = SCore.set_dimension_driving(
            _sk10, _didx10, True)
        _tog10 = Sketch.toggle_dimension_driving(
            _sk10, _idx10)
        _tog10b = SCore.toggle_dimension_driving(
            _sk10, _idx10)
        check("r18s10_driven_apply_and_toggle_agree",
              _didx10 == 1
              and SCore.dimension_is_driving(_sk10, _didx10)
              is False
              and Sketch.dimensional_constraint_indices(_sk10)
              == [_idx10]
              and SCore.all_dimensional_constraint_indices(
                  _sk10) == [_idx10, _didx10]
              and _edit_driven10 is not None
              and "driven" in _edit_driven10
              and _set10[0] is False
              and "already drives" in (_set10[1] or "")
              and SCore.dimension_is_driving(_sk10, _didx10)
              is False
              and _tog10 == (False, None)
              and _tog10b == (True, None)
              and Sketch.dimension_is_driving(_sk10, _idx10)
              is True)

        check("r18s10_describe_and_ref_geos_agree",
              SCore._describe_constraint(_sk10, _idx10)
              == "#1 Distance 60.0000 mm"
              and Sketch._describe_constraint(_sk10, 99)
              == "#100"
              and SCore._dimension_ref_geos(_sk10, _idx10)
              == {_l10}
              and Sketch._driving_dimension_conflicts(
                  _sk10, _didx10) == [_idx10]
              and SCore.dimension_current_value(_sk10, 99)
              == (None, "mm")
              and Sketch.toggle_dimension_driving(_sk10, 99)
              == (None, "no dimension 99"))
    finally:
        App.closeDocument(_doc10.Name)

    # --- R-18 slice 11: S10 modify cluster in SketchCore ---
    check("r18s11_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("trim_edge", "extend_target", "extend_edge",
                 "break_edge", "_s10_geo_endpoints",
                 "_s8_closest_point_on_shape",
                 "S10_PICK_TOL_MM", "S10_EXTEND_TYPES"):
        check("r18s11_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s11_all_moved_names_identity",
          len(MOVED_S11) == 13
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S11),
          "moved=%d" % len(MOVED_S11))

    _defined_s11 = [n for n in MOVED_S11
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s11_moved_defs_live_in_sketchcore",
          len(_defined_s11) == 9,
          "defined=%d" % len(_defined_s11))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s11_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S11 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S11
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s11_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s11(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s11_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s11(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s11_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s11_helpers_resolve_in_sketchcore_globals",
          SCore.trim_edge.__globals__[
              "_s8_closest_point_on_shape"]
          is SCore._s8_closest_point_on_shape
          and SCore.break_edge.__globals__[
              "_s10_geo_endpoints"]
          is SCore._s10_geo_endpoints
          and SCore.extend_target.__globals__[
              "_s10_extend_target_line"]
          is SCore._s10_extend_target_line
          and SCore.extend_target.__globals__[
              "_s10_extend_target_arc"]
          is SCore._s10_extend_target_arc
          and SCore._s10_extend_target_arc.__globals__[
              "_math"] is SCore._math
          and SCore.trim_edge.__globals__["S10_PICK_TOL_MM"]
          == 2.0)

    check("r18s11_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    check("r18s11_constants_agree",
          (SCore.S10_PICK_TOL_MM,
           SCore.S10_BREAK_ENDPOINT_TOL_MM,
           SCore.S10_EXTEND_TARGET_EPS_MM)
          == (2.0, 1.0, 1e-4)
          and Sketch.S10_PICK_TOL_MM == 2.0
          and SCore.S10_EXTEND_TYPES
          == ("Part::GeomLineSegment",
              "Part::GeomArcOfCircle"))

    # Trim / Extend / Break on real sketches, both paths.
    _doc11 = App.newDocument("R18S11")
    try:
        _sk11 = _doc11.addObject("Sketcher::SketchObject",
                                 "Sketch")
        _l11 = _sk11.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(30.0, 0.0, 0.0)),
            False)
        _v11 = _sk11.addGeometry(
            _Part.LineSegment(App.Vector(50.0, -10.0, 0.0),
                              App.Vector(50.0, 10.0, 0.0)),
            False)
        _ends11 = SCore._s10_geo_endpoints(_sk11, _l11)
        _near11 = Sketch._s10_nearest_end(
            _sk11, _l11, App.Vector(28.0, 1.0, 0.0))
        _close11 = SCore._s8_closest_point_on_shape(
            _sk11.Geometry[_l11].toShape(),
            App.Vector(10.0, 3.0, 0.0))
        check("r18s11_endpoints_and_closest_agree",
              _ends11 == (App.Vector(0.0, 0.0, 0.0),
                          App.Vector(30.0, 0.0, 0.0))
              and Sketch._s10_geo_endpoints(_sk11, _l11)
              == _ends11
              and _near11[0] == 2
              and abs(_near11[1] - 5.0 ** 0.5) < 1e-9
              and _close11 == (3.0, App.Vector(10.0, 0.0, 0.0))
              and Sketch._s8_closest_point_on_shape(
                  _sk11.Geometry[_l11].toShape(),
                  App.Vector(10.0, 3.0, 0.0)) == _close11)

        _tgt11, _why11 = SCore.extend_target(_sk11, _l11, 2)
        _ext11 = Sketch.extend_edge(_sk11, _l11, 2)
        check("r18s11_extend_line_agrees",
              _why11 is None
              and _tgt11["increment"] == 20.0
              and _tgt11["point"] == App.Vector(50.0, 0.0, 0.0)
              and _tgt11["target_geo"] == _v11
              and _ext11 == (True, App.Vector(50.0, 0.0, 0.0))
              and SCore._s10_geo_endpoints(_sk11, _l11)[1]
              == App.Vector(50.0, 0.0, 0.0)
              and Sketch.extend_target(_sk11, _v11, 2)
              == (None, "No geometry to extend to"))

        _sk11b = _doc11.addObject("Sketcher::SketchObject",
                                  "SketchArc")
        _a11 = _sk11b.addGeometry(
            _Part.ArcOfCircle(
                _Part.Circle(App.Vector(0.0, 0.0, 0.0),
                             App.Vector(0.0, 0.0, 1.0), 10.0),
                0.0, 1.5707963267948966),
            False)
        _sk11b.addGeometry(
            _Part.LineSegment(App.Vector(-10.0, -5.0, 0.0),
                              App.Vector(-10.0, 5.0, 0.0)),
            False)
        _atgt11, _awhy11 = Sketch.extend_target(_sk11b, _a11, 2)
        check("r18s11_extend_arc_and_refusals_agree",
              _awhy11 is None
              and abs(_atgt11["increment"]
                      - 1.5707963267948966) < 1e-9
              and (_atgt11["point"]
                   - App.Vector(-10.0, 0.0, 0.0)).Length < 1e-6
              and SCore.extend_target(_sk11b, 1, 3)
              == (None, "bad end position 3")
              and Sketch.extend_target(_sk11b, 99, 2)[0] is None)

        _sk11c = _doc11.addObject("Sketcher::SketchObject",
                                  "SketchBreak")
        _l11c = _sk11c.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _bnear11 = SCore.break_edge(
            _sk11c, _l11c, App.Vector(0.5, 0.0, 0.0))
        _brk11 = Sketch.break_edge(
            _sk11c, _l11c, App.Vector(15.0, 0.0, 0.0))
        _bbad11 = None
        try:
            SCore.break_edge(_sk11c, 99, App.Vector(0.0, 0.0, 0.0))
        except ValueError as _exc11:
            _bbad11 = str(_exc11)
        check("r18s11_break_agrees",
              _bnear11[0] is False
              and "near an endpoint" in _bnear11[1]
              and _brk11 == (True, App.Vector(15.0, 0.0, 0.0))
              and len(_sk11c.Geometry) == 2
              and SCore._s10_geo_endpoints(_sk11c, 0)
              == (App.Vector(0.0, 0.0, 0.0),
                  App.Vector(15.0, 0.0, 0.0))
              and _bbad11 == "no geometry 99")

        _sk11d = _doc11.addObject("Sketcher::SketchObject",
                                  "SketchTrim")
        _h11 = _sk11d.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _sk11d.addGeometry(
            _Part.LineSegment(App.Vector(20.0, -10.0, 0.0),
                              App.Vector(20.0, 10.0, 0.0)),
            False)
        _toff11 = None
        try:
            Sketch.trim_edge(_sk11d, _h11,
                             App.Vector(5.0, 20.0, 0.0))
        except ValueError as _exc11b:
            _toff11 = str(_exc11b)
        _trim11 = SCore.trim_edge(
            _sk11d, _h11, App.Vector(30.0, 0.0, 0.0))
        check("r18s11_trim_agrees",
              _toff11 == "point is not on the edge"
              and _trim11 == (True, App.Vector(30.0, 0.0, 0.0))
              and len(_sk11d.Geometry) == 2
              and Sketch._s10_geo_endpoints(_sk11d, 0)
              == (App.Vector(0.0, 0.0, 0.0),
                  App.Vector(20.0, 0.0, 0.0)))
    finally:
        App.closeDocument(_doc11.Name)

    # --- R-18 slice 12: S11 offset/fillet/chamfer in SketchCore ---
    check("r18s12_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("chain_walk", "offset_chain",
                 "offset_distance_to_chain", "find_corner",
                 "fillet_corner", "chamfer_corner",
                 "S11_PICK_TOL_MM", "S11_OFFSET_TYPES"):
        check("r18s12_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s12_all_moved_names_identity",
          len(MOVED_S12) == 19
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S12),
          "moved=%d" % len(MOVED_S12))

    _defined_s12 = [n for n in MOVED_S12
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s12_moved_defs_live_in_sketchcore",
          len(_defined_s12) == 13,
          "defined=%d" % len(_defined_s12))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s12_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S12 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S12
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s12_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s12(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s12_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s12(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s12_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s12_helpers_resolve_in_sketchcore_globals",
          SCore.chain_walk.__globals__["_s10_geo_endpoints"]
          is SCore._s10_geo_endpoints
          and SCore.offset_chain.__globals__["_s11_chain_wire"]
          is SCore._s11_chain_wire
          and SCore.offset_chain.__globals__[
              "_s11_offset_single_line"]
          is SCore._s11_offset_single_line
          and SCore.offset_chain.__globals__["S11_OFFSET_JOIN"]
          == 2
          and SCore.fillet_corner.__globals__[
              "_s11_corner_geometry"]
          is SCore._s11_corner_geometry
          and SCore.fillet_corner.__globals__["_math"]
          is SCore._math
          and SCore.find_corner.__defaults__ == (2.0,))

    check("r18s12_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    check("r18s12_constants_agree",
          (SCore.S11_PICK_TOL_MM, SCore.S11_CHAIN_TOL_MM,
           SCore.S11_CORNER_TOL_MM, SCore.S11_OFFSET_JOIN,
           SCore.S11_OFFSET_MIN_MM)
          == (2.0, 1e-3, 0.01, 2, 0.01)
          and Sketch.S11_PICK_TOL_MM == 2.0
          and SCore.S11_OFFSET_TYPES
          == ("Part::GeomLineSegment",
              "Part::GeomArcOfCircle", "Part::GeomCircle"))

    # Offset / fillet / chamfer on real sketches, both paths.
    _doc12 = App.newDocument("R18S12")
    try:
        def _l_sketch12(name):
            _sk = _doc12.addObject("Sketcher::SketchObject",
                                   name)
            _sk.addGeometry(
                _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                                  App.Vector(40.0, 0.0, 0.0)),
                False)
            _sk.addGeometry(
                _Part.LineSegment(App.Vector(40.0, 0.0, 0.0),
                                  App.Vector(40.0, 30.0, 0.0)),
                False)
            return _sk

        _sk12 = _l_sketch12("Sketch")
        _chain12, _why12 = SCore.chain_walk(_sk12, 0)
        _sk12c = _doc12.addObject("Sketcher::SketchObject",
                                  "SketchCircle")
        _sk12c.addGeometry(
            _Part.Circle(App.Vector(0.0, 0.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 10.0),
            False)
        check("r18s12_chain_walk_agrees",
              _why12 is None
              and _chain12["geos"] == [0, 1]
              and _chain12["closed"] is False
              and _chain12["legs"] == [
                  (0, App.Vector(0.0, 0.0, 0.0),
                   App.Vector(40.0, 0.0, 0.0)),
                  (1, App.Vector(40.0, 0.0, 0.0),
                   App.Vector(40.0, 30.0, 0.0))]
              and Sketch.chain_walk(_sk12, 0) == (_chain12, None)
              and SCore.chain_walk(_sk12, 99)
              == (None, "no geometry 99")
              and Sketch.chain_walk(_sk12c, 0)
              == ({"geos": [0], "closed": True, "legs": []},
                  None))

        check("r18s12_offset_distance_agrees",
              SCore.offset_distance_to_chain(
                  _sk12, _chain12, App.Vector(20.0, 3.0, 0.0))
              == 3.0
              and Sketch.offset_distance_to_chain(
                  _sk12, _chain12, App.Vector(45.0, 15.0, 0.0))
              == 5.0
              and SCore.offset_distance_to_chain(
                  _sk12, _chain12, "bad") is None)

        _sk12s = _doc12.addObject("Sketcher::SketchObject",
                                  "SketchSingle")
        _sk12s.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _chain12s, _why12s = Sketch.chain_walk(_sk12s, 0)
        _off12s = SCore.offset_chain(
            _sk12s, _chain12s, 5.0, App.Vector(20.0, 10.0, 0.0))
        check("r18s12_offset_single_line_agrees",
              _why12s is None
              and Sketch.offset_chain(
                  _sk12s, _chain12s, 0.0,
                  App.Vector(20.0, 10.0, 0.0))
              == (False, "offset distance must be positive")
              and _off12s == (True, {"geos": [1],
                                     "warnings": []})
              and SCore._s10_geo_endpoints(_sk12s, 1)
              == (App.Vector(0.0, 5.0, 0.0),
                  App.Vector(40.0, 5.0, 0.0)))

        _sk12w = _l_sketch12("SketchWire")
        _chain12w, _why12w = Sketch.chain_walk(_sk12w, 0)
        _off12w = SCore.offset_chain(
            _sk12w, _chain12w, 5.0, App.Vector(20.0, 10.0, 0.0))
        check("r18s12_offset_wire_agrees",
              _why12w is None
              and _off12w == (True, {"geos": [2, 3],
                                     "warnings": []})
              and Sketch._s10_geo_endpoints(_sk12w, 2)
              == (App.Vector(0.0, 5.0, 0.0),
                  App.Vector(35.0, 5.0, 0.0))
              and SCore._s10_geo_endpoints(_sk12w, 3)
              == (App.Vector(35.0, 5.0, 0.0),
                  App.Vector(35.0, 30.0, 0.0)))

        _corner12, _cwhy12 = Sketch.find_corner(
            _sk12, App.Vector(40.5, 0.5, 0.0))
        _geom12 = SCore._s11_corner_geometry(_sk12, _corner12)
        _refs12 = Sketch._s11_corner_ref_points(_sk12, _corner12)
        check("r18s12_find_corner_agrees",
              _cwhy12 is None
              and _corner12["g1"] == 0
              and _corner12["g2"] == 1
              and _corner12["corner"]
              == App.Vector(40.0, 0.0, 0.0)
              and (_corner12["pos1"], _corner12["pos2"]) == (2, 1)
              and SCore.find_corner(
                  _sk12, App.Vector(0.0, 20.0, 0.0))
              == (None, "no line corner near the click")
              and abs(_geom12[0] - 1.5707963267948966) < 1e-12
              and _geom12[1:] == (40.0, 30.0)
              and _refs12 == (App.Vector(39.0, 0.0, 0.0),
                              App.Vector(40.0, 1.0, 0.0)))

        _fil12big = SCore.fillet_corner(_sk12, _corner12, 100.0)
        _fil12 = Sketch.fillet_corner(_sk12, _corner12, 5.0)
        check("r18s12_fillet_agrees",
              _fil12big == (False, "radius too large for this "
                            "corner (max 29.99 mm)")
              and _fil12[0] is True
              and _fil12[1]["arc"] == 2
              and (_fil12[1]["tangent_points"][0]
                   - App.Vector(35.0, 0.0, 0.0)).Length < 1e-6
              and (_fil12[1]["tangent_points"][1]
                   - App.Vector(40.0, 5.0, 0.0)).Length < 1e-6
              and len(_sk12.Geometry) == 3)

        _sk12h = _l_sketch12("SketchChamfer")
        _corner12h, _cwhy12h = SCore.find_corner(
            _sk12h, App.Vector(40.0, 0.0, 0.0))
        _ch12big = Sketch.chamfer_corner(_sk12h, _corner12h,
                                         100.0)
        _ch12 = SCore.chamfer_corner(_sk12h, _corner12h, 5.0)
        check("r18s12_chamfer_agrees",
              _cwhy12h is None
              and _ch12big == (False, "distance too large for "
                               "this corner (max 29.99 mm)")
              and _ch12[0] is True
              and _ch12[1]["line"] == 3
              and _ch12[1]["arc"] == 2
              and (_ch12[1]["tangent_points"][0]
                   - App.Vector(35.0, 0.0, 0.0)).Length < 1e-6
              and (_ch12[1]["tangent_points"][1]
                   - App.Vector(40.0, 5.0, 0.0)).Length < 1e-6
              and len(_sk12h.Geometry) == 4)
    finally:
        App.closeDocument(_doc12.Name)

    # --- R-18 slice 13: S12 mirror/patterns/move/scale/copy --
    check("r18s13_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("mirror_geometries", "rectangular_pattern",
                 "circular_pattern", "move_geometries",
                 "copy_geometries", "scale_geometries",
                 "S12_PICK_TOL_MM", "S12_MIRROR_REF"):
        check("r18s13_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s13_all_moved_names_identity",
          len(MOVED_S13) == 17
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S13),
          "moved=%d" % len(MOVED_S13))

    _defined_s13 = [n for n in MOVED_S13
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s13_moved_defs_live_in_sketchcore",
          len(_defined_s13) == 13,
          "defined=%d" % len(_defined_s13))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s13_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S13 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S13
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s13_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s13(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s13_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s13(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s13_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s13_helpers_resolve_in_sketchcore_globals",
          SCore.mirror_geometries.__globals__["_s12_valid_ids"]
          is SCore._s12_valid_ids
          and SCore.mirror_geometries.__globals__["S12_MIRROR_REF"]
          == "Part::GeomLineSegment"
          and SCore.circular_pattern.__globals__[
              "_s12_rotate_geometry"]
          is SCore._s12_rotate_geometry
          and SCore.circular_pattern.__globals__[
              "S12_CIRCPAT_TYPES"] == SCore.S12_CIRCPAT_TYPES
          and SCore.copy_geometries.__globals__[
              "_s10_geo_endpoints"]
          is SCore._s10_geo_endpoints
          and SCore.scale_geometries.__globals__[
              "_s12_joint_constraints"]
          is SCore._s12_joint_constraints
          and SCore.scale_geometries.__globals__[
              "S12_SCALE_TYPES"] == SCore.S12_SCALE_TYPES
          and SCore._s12_rotate_point.__globals__["_math"]
          is SCore._math
          and SCore.rectangular_pattern.__defaults__
          == (1.0, True, True)
          and SCore.copy_geometries.__defaults__ == (False,))

    check("r18s13_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    check("r18s13_constants_agree",
          SCore.S12_PICK_TOL_MM == 2.0
          and Sketch.S12_PICK_TOL_MM == 2.0
          and SCore.S12_MIRROR_REF == "Part::GeomLineSegment"
          and SCore.S12_CIRCPAT_TYPES
          == ("Part::GeomLineSegment",
              "Part::GeomArcOfCircle", "Part::GeomCircle")
          and SCore.S12_SCALE_TYPES == SCore.S12_CIRCPAT_TYPES)

    # Mirror / patterns / move / copy / scale on real
    # sketches, both paths.
    _doc13 = App.newDocument("R18S13")
    try:
        def _line13(_sk, _p, _q):
            return _sk.addGeometry(
                _Part.LineSegment(App.Vector(*_p),
                                  App.Vector(*_q)),
                False)

        _sk13 = _doc13.addObject("Sketcher::SketchObject",
                                 "SketchMirror")
        _line13(_sk13, (10.0, 0.0, 0.0), (20.0, 5.0, 0.0))
        check("r18s13_valid_ids_agrees",
              SCore._s12_valid_ids(_sk13, [0]) == ([0], None)
              and Sketch._s12_valid_ids(_sk13, [])
              == (None, "nothing selected")
              and SCore._s12_valid_ids(_sk13, [99])
              == (None, "geometry 99 does not exist")
              and Sketch._s12_valid_ids(_sk13, "x")
              == (None, "bad geometry selection 'x'"))

        _sk13b = _doc13.addObject("Sketcher::SketchObject",
                                  "SketchMirrorBad")
        _sk13b.addGeometry(
            _Part.Circle(App.Vector(0.0, 0.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 10.0),
            False)
        _line13(_sk13b, (20.0, 0.0, 0.0), (30.0, 0.0, 0.0))
        _mir13, _merr13 = SCore.mirror_geometries(_sk13, [0], -2)
        check("r18s13_mirror_agrees",
              _merr13 is None and _mir13 == [1]
              and SCore._s10_geo_endpoints(_sk13, 1)
              == (App.Vector(-10.0, 0.0, 0.0),
                  App.Vector(-20.0, 5.0, 0.0))
              and Sketch.mirror_geometries(_sk13b, [1], 0)
              == (None, "the mirror line must be a line "
                  "(that is a Part::GeomCircle)")
              and SCore.mirror_geometries(_sk13, [0], 0)
              == (None, "cannot mirror the mirror line itself"))

        check("r18s13_symmetric_constraints_agree",
              SCore.add_symmetric_constraints(
                  _sk13, [0], [1, 2], -2)
              == (0, ["mismatched mirror pairs"])
              and Sketch.add_symmetric_constraints(
                  _sk13, [0], _mir13, -2) == (2, [])
              and len(_sk13.Constraints) == 2)

        _sk13r = _doc13.addObject("Sketcher::SketchObject",
                                  "SketchRect")
        _line13(_sk13r, (0.0, 0.0, 0.0), (10.0, 0.0, 0.0))
        _rect13 = Sketch.rectangular_pattern(
            _sk13r, [0], App.Vector(20.0, 0.0, 0.0), 2, 3)
        check("r18s13_rectangular_pattern_agrees",
              SCore.rectangular_pattern(
                  _sk13r, [0], App.Vector(20.0, 0.0, 0.0), 0, 2)
              == (False, "rows and columns must be at least 1")
              and SCore.rectangular_pattern(
                  _sk13r, [0], App.Vector(0.0, 0.0, 0.0), 2, 2)
              == (False, "spacing must be positive")
              and _rect13 == (True, {"rows": 2, "cols": 3,
                                     "new_geos": 10})
              and len(_sk13r.Geometry) == 11
              and SCore._s10_geo_endpoints(_sk13r, 1)
              == (App.Vector(20.0, 0.0, 0.0),
                  App.Vector(30.0, 0.0, 0.0))
              and Sketch._s10_geo_endpoints(_sk13r, 5)
              == (App.Vector(0.0, -20.0, 0.0),
                  App.Vector(10.0, -20.0, 0.0)))

        _sk13c = _doc13.addObject("Sketcher::SketchObject",
                                  "SketchCirc")
        _line13(_sk13c, (10.0, 0.0, 0.0), (20.0, 0.0, 0.0))
        _circ13, _cerr13 = Sketch.circular_pattern(
            _sk13c, [0], App.Vector(0.0, 0.0, 0.0), 360, 4)
        _circ_pts13 = [SCore._s10_geo_endpoints(_sk13c, _i)
                       for _i in (_circ13 or [])]
        check("r18s13_circular_pattern_agrees",
              SCore.circular_pattern(
                  _sk13c, [0], App.Vector(0.0, 0.0, 0.0), 360, 1)
              == (None, "count must be at least 2")
              and SCore.circular_pattern(
                  _sk13c, [0], App.Vector(0.0, 0.0, 0.0), 0, 4)
              == (None, "angle must be between -360 and 360, "
                  "not zero")
              and _cerr13 is None and _circ13 == [1, 2, 3]
              and (_circ_pts13[0][0]
                   - App.Vector(0.0, 10.0, 0.0)).Length < 1e-9
              and (_circ_pts13[0][1]
                   - App.Vector(0.0, 20.0, 0.0)).Length < 1e-9
              and (_circ_pts13[1][0]
                   - App.Vector(-10.0, 0.0, 0.0)).Length < 1e-9
              and (_circ_pts13[2][1]
                   - App.Vector(0.0, -20.0, 0.0)).Length < 1e-9
              and (SCore._s12_rotate_point(
                       App.Vector(10.0, 0.0, 0.0),
                       App.Vector(0.0, 0.0, 0.0),
                       1.5707963267948966)
                   - App.Vector(0.0, 10.0, 0.0)).Length < 1e-9)

        _sk13m = _doc13.addObject("Sketcher::SketchObject",
                                  "SketchMoveCopy")
        _line13(_sk13m, (0.0, 0.0, 0.0), (10.0, 0.0, 0.0))
        _copy13, _copyerr13 = Sketch.copy_geometries(
            _sk13m, [0], App.Vector(0.0, 20.0, 0.0))
        check("r18s13_move_copy_agree",
              SCore.copy_geometries(
                  _sk13m, [0], App.Vector(0.0, 0.0, 0.0))
              == (None, "copy displacement must not be zero")
              and _copyerr13 is None and _copy13 == [1]
              and SCore._s10_geo_endpoints(_sk13m, 1)
              == (App.Vector(0.0, 20.0, 0.0),
                  App.Vector(10.0, 20.0, 0.0))
              and len(_sk13m.Geometry) == 3
              and SCore.move_geometries(_sk13m, [0], "bad")
              == (False, "bad displacement 'bad'")
              and Sketch.move_geometries(
                  _sk13m, [0], App.Vector(5.0, 5.0, 0.0))
              == (True, None)
              and SCore._s10_geo_endpoints(_sk13m, 0)
              == (App.Vector(5.0, 5.0, 0.0),
                  App.Vector(15.0, 5.0, 0.0)))

        _sk13s = _doc13.addObject("Sketcher::SketchObject",
                                  "SketchScale")
        _line13(_sk13s, (0.0, 0.0, 0.0), (40.0, 0.0, 0.0))
        _line13(_sk13s, (40.0, 0.0, 0.0), (40.0, 30.0, 0.0))
        _scale13, _sinfo13 = Sketch.scale_geometries(
            _sk13s, [0, 1], App.Vector(0.0, 0.0, 0.0), 0.5)
        _scaled_circ13 = SCore._s12_scaled_geometry(
            _Part.Circle(App.Vector(10.0, 0.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 5.0),
            App.Vector(0.0, 0.0, 0.0), 2)
        check("r18s13_scale_agrees",
              SCore.scale_geometries(
                  _sk13s, [0, 1], App.Vector(0.0, 0.0, 0.0), 0)
              == (None, "factor must be positive")
              and SCore.scale_geometries(
                  _sk13s, [0, 1], App.Vector(0.0, 0.0, 0.0), "x")
              == (None, "bad factor 'x'")
              and _scale13 == [0, 1]
              and _sinfo13 == {"dropped": 0, "rejoined": 1}
              and SCore._s10_geo_endpoints(_sk13s, 0)
              == (App.Vector(0.0, 0.0, 0.0),
                  App.Vector(20.0, 0.0, 0.0))
              and Sketch._s10_geo_endpoints(_sk13s, 1)
              == (App.Vector(20.0, 0.0, 0.0),
                  App.Vector(20.0, 15.0, 0.0))
              and len(_sk13s.Geometry) == 2
              and len(_sk13s.Constraints) == 1
              and SCore._s12_scale_point(
                  App.Vector(10.0, 20.0, 0.0),
                  App.Vector(0.0, 0.0, 0.0), 2)
              == App.Vector(20.0, 40.0, 0.0)
              and _scaled_circ13.Center
              == App.Vector(20.0, 0.0, 0.0)
              and _scaled_circ13.Radius == 10.0)
    finally:
        App.closeDocument(_doc13.Name)

    # --- R-18 slice 14: S7 constraint engine ---
    check("r18s14_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("modern_constraint_catalog",
                 "apply_modern_constraint",
                 "constraint_phase_prompt", "nearest_geo_ref",
                 "nearest_center_ref", "line_center_point",
                 "_S7_CENTER_TYPES", "CURVATURE_UNAVAILABLE"):
        check("r18s14_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s14_all_moved_names_identity",
          len(MOVED_S14) == 23
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S14),
          "moved=%d" % len(MOVED_S14))

    _defined_s14 = [n for n in MOVED_S14
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s14_moved_defs_live_in_sketchcore",
          len(_defined_s14) == 18,
          "defined=%d" % len(_defined_s14))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s14_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S14 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S14
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s14_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s14(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s14_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s14(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s14_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s14_helpers_resolve_in_sketchcore_globals",
          SCore.apply_modern_constraint.__globals__[
              "_s7_build_constraints"]
          is SCore._s7_build_constraints
          and SCore.apply_modern_constraint.__globals__[
              "_s7_rollback"] is SCore._s7_rollback
          and SCore.apply_modern_constraint.__globals__[
              "_s7_note"] is SCore._s7_note
          and SCore._s7_build_constraints.__globals__[
              "_s7_catalog_entry"] is SCore._s7_catalog_entry
          and SCore._s7_build_constraints.__globals__[
              "CURVATURE_UNAVAILABLE"]
          == SCore.CURVATURE_UNAVAILABLE
          and SCore._s7_build_constraints.__globals__[
              "_S7_LINE_TYPE"] == "Part::GeomLineSegment"
          and SCore._s7_build_constraints.__globals__[
              "Sketcher"] is SCore.Sketcher
          and SCore.nearest_geo_ref.__globals__["Part"]
          is SCore.Part
          and SCore._s7_line_angle_deg.__globals__["_math"]
          is SCore._math
          and SCore.nearest_geo_ref.__defaults__ == (2.0,)
          and SCore.nearest_center_ref.__defaults__ == (1.0,)
          and SCore.nearest_line_center.__defaults__ == (2.0,)
          and SCore._s7_pick_geo.__defaults__ == (None,))

    check("r18s14_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch._s14b_constraint_icon.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "_s14b_constraint_icon"))

    check("r18s14_constants_agree",
          SCore._S7_CENTER_TYPES
          == ("Part::GeomCircle", "Part::GeomArcOfCircle",
              "Part::GeomEllipse")
          and Sketch._S7_LINE_TYPE == "Part::GeomLineSegment"
          and SCore._S7_RC_TEXT[-3] == "conflicting"
          and SCore._S7_PICK_WHAT["point"] == "a point"
          and SCore.CURVATURE_UNAVAILABLE.startswith(
              "Curvature is not available yet"))

    # Constraint engine on a real sketch, both paths.
    _doc14 = App.newDocument("R18S14")
    try:
        def _err14(_fn):
            try:
                _fn()
            except ValueError as _exc:
                return str(_exc)
            return None

        _cat14 = SCore.modern_constraint_catalog()
        _cat14[0]["key"] = "mutated"
        check("r18s14_catalog_agrees",
              len(_cat14) == 12
              and [e["key"] for e in
                   Sketch.modern_constraint_catalog()]
              == ["horver", "coincident", "tangent", "equal",
                  "perpendicular", "parallel", "fixed",
                  "midpoint", "concentric", "colinear",
                  "symmetric", "curvature"]
              and Sketch.modern_constraint_catalog()[-1][
                  "unavailable"]
              == SCore.CURVATURE_UNAVAILABLE
              and _err14(lambda: SCore._s7_catalog_entry(
                  "bogus"))
              == "unknown Modern constraint 'bogus'")

        check("r18s14_prompt_rc_agree",
              SCore.constraint_phase_prompt("coincident", [])
              == Sketch.constraint_phase_prompt(
                  "coincident", [])
              and SCore.constraint_phase_prompt(
                  "coincident", [("point", (0, 1))])
              == "Picked 1 of 2 \u2014 now pick a point, "
                 "or a line."
              and SCore._s7_rc_message("parallel", -3)
              == "parallel \u2014 conflicting; nothing added"
              and Sketch._s7_rc_message("parallel", 99)
              == "parallel \u2014 solver rc 99; nothing added")

        _sk14 = _doc14.addObject("Sketcher::SketchObject",
                                 "SketchConstraints")
        _sk14.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _sk14.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 10.0, 0.0),
                              App.Vector(40.0, 10.0, 0.0)),
            False)
        _sk14.addGeometry(
            _Part.Circle(App.Vector(60.0, 0.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 10.0),
            False)
        _sk14.addGeometry(
            _Part.Circle(App.Vector(60.0, 0.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 5.0),
            False)

        check("r18s14_geo_point_angle_agree",
              SCore._s7_geo_type(_sk14, 0)
              == "Part::GeomLineSegment"
              and Sketch._s7_geo_type(_sk14, 2)
              == "Part::GeomCircle"
              and SCore._s7_point_ok(_sk14, 0, 1) is True
              and SCore._s7_point_ok(_sk14, 0, 3) is False
              and Sketch._s7_point_ok(_sk14, 2, 3) is True
              and SCore._s7_point_ok(_sk14, -1, 1) is True
              and SCore._s7_line_angle_deg(_sk14, 0) == 0.0
              and SCore._s7_pick_point(
                  _sk14, ("point", (0, 1))) == (0, 1)
              and Sketch._s7_pick_geo(
                  _sk14, ("geo", 1),
                  (SCore._S7_LINE_TYPE,)) == 1
              and _err14(lambda: SCore._s7_geo(_sk14, 99))
              == "no geometry 99")

        check("r18s14_nearest_agrees",
              SCore.nearest_geo_ref(
                  _sk14, App.Vector(20.0, 0.5, 0.0))
              == (0, 0.5)
              and Sketch.nearest_center_ref(
                  _sk14, App.Vector(60.4, 0.0, 0.0)) == (2, 3)
              and SCore.line_center_point(_sk14, 0)
              == App.Vector(20.0, 0.0, 0.0)
              and SCore.line_center_point(_sk14, 2) is None
              and Sketch.nearest_line_center(
                  _sk14, App.Vector(20.0, 0.5, 0.0))
              == (0, 0.5))

        _build14 = SCore._s7_build_constraints(
            _sk14, "colinear", [("geo", 0), ("geo", 1)])
        check("r18s14_build_agrees",
              [c.Type for c in _build14]
              == ["Parallel", "PointOnObject"]
              and [c.Type for c in
                   Sketch._s7_build_constraints(
                       _sk14, "horver", [("geo", 0)])]
              == ["Horizontal"]
              and SCore._s7_note("colinear", _build14)
              == "Colinear applied"
              and len(_sk14.Constraints) == 0)

        check("r18s14_apply_agrees",
              Sketch.apply_modern_constraint(
                  _sk14, "parallel",
                  [("geo", 0), ("geo", 1)])
              == {"indices": [0], "rc": 0,
                  "note": "Parallel applied"}
              and SCore.apply_modern_constraint(
                  _sk14, "concentric",
                  [("geo", 2), ("geo", 3)])
              == {"indices": [1], "rc": 0,
                  "note": "Concentric applied"}
              and [c.Type for c in _sk14.Constraints]
              == ["Parallel", "Coincident"])

        check("r18s14_refusals_agree",
              _err14(lambda: SCore.apply_modern_constraint(
                  _sk14, "curvature", []))
              == SCore.CURVATURE_UNAVAILABLE
              and _err14(lambda: Sketch.apply_modern_constraint(
                  _sk14, "equal", [("geo", 0), ("geo", 0)]))
              == "equal needs two different geometries"
              and _err14(lambda: SCore.apply_modern_constraint(
                  _sk14, "perpendicular",
                  [("geo", 0), ("geo", 2)]))
              == "geometry 2 is Part::GeomCircle, not "
                 "Part::GeomLineSegment"
              and len(_sk14.Constraints) == 2)
    finally:
        App.closeDocument(_doc14.Name)

    # --- R-18 slice 15: S8 snap / inference engine ---
    check("r18s15_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("snap_candidates", "best_snap",
                 "apply_snap_inference", "nearest_point_ref",
                 "_constraint_signatures",
                 "tangent_points_from_point", "SNAP_TOL_MM",
                 "_S8_SNAP_RULE"):
        check("r18s15_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s15_all_moved_names_identity",
          len(MOVED_S15) == 19
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S15),
          "moved=%d" % len(MOVED_S15))

    _defined_s15 = [n for n in MOVED_S15
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s15_moved_defs_live_in_sketchcore",
          len(_defined_s15) == 14,
          "defined=%d" % len(_defined_s15))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s15_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S15 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S15
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s15_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s15(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s15_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s15(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s15_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s15_helpers_resolve_in_sketchcore_globals",
          SCore.snap_candidates.__globals__[
              "nearest_point_ref"]
          is SCore.nearest_point_ref
          and SCore.snap_candidates.__globals__[
              "_line_intersection"]
          is SCore._line_intersection
          and SCore.snap_candidates.__globals__[
              "ORIGIN_SNAP_MM"] == 2.0
          and SCore.snap_candidates.__globals__[
              "_S7_LINE_TYPE"] == "Part::GeomLineSegment"
          and SCore.snap_candidates.__globals__[
              "_s8_closest_point_on_shape"]
          is SCore._s8_closest_point_on_shape
          and SCore.snap_candidates.__globals__[
              "nearest_line_center"]
          is SCore.nearest_line_center
          and SCore.apply_snap_inference.__globals__[
              "apply_modern_constraint"]
          is SCore.apply_modern_constraint
          and SCore.apply_snap_inference.__globals__[
              "_s7_rollback"] is SCore._s7_rollback
          and SCore.apply_snap_inference.__globals__[
              "_constraint_signatures"]
          is SCore._constraint_signatures
          and SCore.tangent_points_from_point.__globals__[
              "_math"] is SCore._math
          and SCore.snap_candidates.__defaults__
          == (None, None, 2.0, None, 2.0)
          and SCore.nearest_point_ref.__defaults__ == (1.0,)
          and SCore._s8_snap_hint_text.__defaults__
          == (False,))

    check("r18s15_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch._s14b_constraint_icon.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch")
          and Sketch.snap_to_origin.__defaults__
          == (SCore.ORIGIN_SNAP_MM,))

    check("r18s15_constants_agree",
          SCore.ORIGIN_SNAP_MM == 2.0
          and Sketch.SNAP_TOL_MM == 2.0
          and SCore._S8_SNAP_PRIORITY
          == ("endpoint", "midpoint", "center",
              "intersection", "tangent", "perpendicular",
              "oncurve", "origin", "grid")
          and SCore._S8_SNAP_RULE["endpoint"]
          == "snap-endpoint"
          and Sketch._S8_SNAP_RULE["grid"] == "snap-grid"
          and SCore._S8_GEO_LABEL["Part::GeomCircle"]
          == "Circle")

    # Snap engine on a real sketch, both paths.
    _doc15 = App.newDocument("R18S15")
    try:
        _sk15 = _doc15.addObject("Sketcher::SketchObject",
                                 "SketchSnap")
        _sk15.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _sk15.addGeometry(
            _Part.LineSegment(App.Vector(20.0, -20.0, 0.0),
                              App.Vector(20.0, 20.0, 0.0)),
            False)
        _sk15.addGeometry(
            _Part.Circle(App.Vector(60.0, 0.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 10.0),
            False)

        _tp15 = SCore.tangent_points_from_point(
            App.Vector(0.0, 0.0, 0.0), 10.0,
            App.Vector(20.0, 0.0, 0.0))
        check("r18s15_pure_helpers_agree",
              len(_tp15) == 2
              and abs(_tp15[0].x - 5.0) < 1e-9
              and abs(abs(_tp15[0].y) - 8.6602540378) < 1e-9
              and Sketch.tangent_points_from_point(
                  App.Vector(0.0, 0.0, 0.0), 10.0,
                  App.Vector(5.0, 0.0, 0.0)) == []
              and SCore.perpendicular_foot(
                  App.Vector(20.0, 10.0, 0.0),
                  App.Vector(0.0, 0.0, 0.0),
                  App.Vector(40.0, 0.0, 0.0))
              == App.Vector(20.0, 0.0, 0.0)
              and Sketch.perpendicular_foot(
                  App.Vector(50.0, 10.0, 0.0),
                  App.Vector(0.0, 0.0, 0.0),
                  App.Vector(40.0, 0.0, 0.0)) is None
              and SCore.snap_to_grid(
                  App.Vector(13.2, 7.6, 0.0), 5.0)
              == App.Vector(15.0, 10.0, 0.0)
              and Sketch.snap_to_grid(
                  App.Vector(1.0, 1.0, 0.0), 0) is None
              and SCore._line_intersection(
                  App.Vector(0.0, 0.0, 0.0),
                  App.Vector(1.0, 0.0, 0.0),
                  App.Vector(10.0, -10.0, 0.0),
                  App.Vector(0.0, 1.0, 0.0))
              == App.Vector(10.0, 0.0, 0.0)
              and Sketch._line_intersection(
                  App.Vector(0.0, 0.0, 0.0),
                  App.Vector(1.0, 0.0, 0.0),
                  App.Vector(0.0, 10.0, 0.0),
                  App.Vector(1.0, 0.0, 0.0)) is None)

        check("r18s15_nearest_and_label_agree",
              SCore.nearest_point_ref(
                  _sk15, App.Vector(39.5, 0.4, 0.0),
                  tolerance=2.0) == (0, 2)
              and Sketch.nearest_point_ref(
                  _sk15, App.Vector(0.5, 0.5, 0.0))
              == (-1, 1)
              and SCore.nearest_point_ref(
                  _sk15, App.Vector(100.0, 100.0, 0.0))
              is None
              and SCore._s8_geo_label(_sk15, 0) == "Line 1"
              and Sketch._s8_geo_label(_sk15, 2)
              == "Circle 3"
              and SCore._s8_geo_label(_sk15, 99)
              == "Geometry 100")

        _cands15 = SCore.snap_candidates(
            _sk15, App.Vector(39.5, 0.4, 0.0))
        check("r18s15_candidates_agree",
              [c["kind"] for c in _cands15]
              == ["endpoint", "oncurve"]
              and _cands15[0]["rule"] == "snap-endpoint"
              and _cands15[0]["point"]
              == App.Vector(40.0, 0.0, 0.0)
              and _cands15[0]["refs"] == {"point": (0, 2)}
              and [c["kind"] for c in
                   Sketch.snap_candidates(
                       _sk15, App.Vector(60.4, 0.4, 0.0))]
              == ["center"]
              and [c["kind"] for c in
                   SCore.snap_candidates(
                       _sk15, App.Vector(20.4, 0.4, 0.0))]
              == ["midpoint", "intersection", "oncurve"]
              and Sketch.snap_candidates(
                  _sk15, App.Vector(100.0, 100.0, 0.0))
              == [])

        _create15 = SCore.snap_create_point(
            _sk15, App.Vector(39.5, 0.4, 0.0))
        _grid15 = Sketch.best_snap(
            _sk15, App.Vector(14.6, 9.7, 0.0), grid_size=5.0)
        check("r18s15_best_and_create_agree",
              SCore.best_snap(
                  _sk15, App.Vector(39.5, 0.4, 0.0))["kind"]
              == "endpoint"
              and Sketch.best_snap(
                  _sk15, App.Vector(20.4, 0.4, 0.0))["kind"]
              == "midpoint"
              and _create15[0] == App.Vector(40.0, 0.0, 0.0)
              and _create15[1]["kind"] == "endpoint"
              and Sketch.snap_create_point(
                  _sk15, App.Vector(100.0, 100.0, 0.0))
              == (App.Vector(100.0, 100.0, 0.0), None)
              and _grid15 is not None
              and _grid15["kind"] == "grid"
              and _grid15["point"]
              == App.Vector(15.0, 10.0, 0.0))

        check("r18s15_text_agree",
              SCore._s8_snap_target_text(
                  _sk15, {"kind": "endpoint",
                          "refs": {"point": (0, 2)}})
              == "endpoint of Line 1"
              and Sketch._s8_snap_target_text(
                  _sk15, {"kind": "intersection",
                          "refs": {"lines": (0, 1)}})
              == "intersection of Line 1 + Line 2"
              and SCore._s8_snap_hint_text(
                  _sk15, {"kind": "midpoint",
                          "refs": {"line": 0}})
              == "Snap: midpoint of Line 1 \u2014 "
                 "Midpoint inferred"
              and Sketch._s8_snap_hint_text(
                  _sk15, {"kind": "center",
                          "refs": {"point": (2, 3)}},
                  suppressed=True)
              == "Snap: centre of Circle 3 \u2014 "
                 "Coincident suppressed (see Assumptions)"
              and SCore._s8_snap_hint_text(
                  _sk15, {"kind": "grid", "refs": {}})
              == "Snap: grid point")

        _sk15b = _doc15.addObject("Sketcher::SketchObject",
                                  "SketchApply")
        _sk15b.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _sk15b.addGeometry(
            _Part.LineSegment(App.Vector(40.0, 0.0, 0.0),
                              App.Vector(40.0, 30.0, 0.0)),
            False)
        _snap15 = {"kind": "endpoint",
                   "rule": "snap-endpoint",
                   "refs": {"point": (0, 2)}}
        _applied15 = SCore.apply_snap_inference(
            _sk15b, _snap15, 1, 1)
        check("r18s15_apply_agrees",
              _applied15["snap_rule"] == "snap-endpoint"
              and _applied15["kind"] == "endpoint"
              and _applied15["suppressed"] is False
              and len(_applied15["applied"]) == 1
              and _applied15["applied"][0]["rule"]
              == "infer-coincident"
              and _applied15["applied"][0]["indices"] == [0]
              and _applied15["applied"][0]["signatures"]
              == [("Coincident", 1, 1, 0, 2, -2000, 0)]
              and _applied15["note"]
              == "Endpoint of line 1 \u2014 "
                 "Coincident applied"
              and Sketch._constraint_signatures(_sk15b, [0])
              == [("Coincident", 1, 1, 0, 2, -2000, 0)]
              and Sketch.find_constraint_by_signature(
                  _sk15b,
                  SCore._constraint_signature(
                      _sk15b.Constraints[0])) == 0)

        def _err15(_fn):
            try:
                _fn()
            except ValueError as _exc:
                return str(_exc)
            return None

        check("r18s15_grid_suppressed_refusal_agree",
              Sketch.apply_snap_inference(
                  _sk15b,
                  {"kind": "grid", "rule": "snap-grid",
                   "refs": {}}, 1, 2)
              == {"snap_rule": "snap-grid", "kind": "grid",
                  "applied": [], "suppressed": False,
                  "note": "Snapped to grid point"}
              and SCore.apply_snap_inference(
                  _sk15b, _snap15, 1, 2,
                  is_suppressed=lambda rule: True)
              == {"snap_rule": "snap-endpoint",
                  "kind": "endpoint", "applied": [],
                  "suppressed": True,
                  "note": "Snap: endpoint of Line 1 "
                          "\u2014 suppressed, no "
                          "constraint added"}
              and _err15(lambda: SCore.apply_snap_inference(
                  _sk15b,
                  {"kind": "bogus", "rule": "snap-bogus",
                   "refs": {}}, 1, 2))
              == "unknown snap kind 'bogus'"
              and len(_sk15b.Constraints) == 1)
    finally:
        App.closeDocument(_doc15.Name)

    # --- R-18 slice 16: S5 ellipse/slot/polygon/text ---
    check("r18s16_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("add_ellipse", "add_slot", "add_polygon",
                 "add_text", "ellipse_params", "slot_centers",
                 "polygon_points", "default_text_font"):
        check("r18s16_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s16_all_moved_names_identity",
          len(MOVED_S16) == 23
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S16),
          "moved=%d" % len(MOVED_S16))

    _defined_s16 = [n for n in MOVED_S16
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s16_moved_defs_live_in_sketchcore",
          len(_defined_s16) == 23,
          "defined=%d" % len(_defined_s16))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s16_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S16 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S16
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s16_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s16(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s16_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s16(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s16_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s16_helpers_resolve_in_sketchcore_globals",
          SCore.add_ellipse.__globals__["ORIGIN_SNAP_MM"] == 2.0
          and SCore.add_ellipse.__globals__[
              "_ellipse_raw_params"]
          is SCore._ellipse_raw_params
          and SCore.add_ellipse.__globals__["_add_ellipse_axes"]
          is SCore._add_ellipse_axes
          and SCore.add_slot.__globals__["slot_centers"]
          is SCore.slot_centers
          and SCore.add_slot.__globals__["slot_arcs"]
          is SCore.slot_arcs
          and SCore.add_polygon.__globals__["polygon_points"]
          is SCore.polygon_points
          and SCore.add_text.__globals__["default_text_font"]
          is SCore.default_text_font
          and SCore.ellipse_minor_radius.__globals__[
              "_math"] is SCore._math
          and SCore.add_ellipse.__defaults__ == (None, None)
          and SCore.add_slot.__defaults__ == (None, None)
          and SCore.polygon_points.__defaults__ == (0.0,)
          and SCore.add_polygon.__defaults__ == (None,)
          and SCore.add_text.__defaults__ == (10.0, None))

    check("r18s16_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch._s14b_constraint_icon.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    _v16 = App.Vector
    _raw16 = SCore._ellipse_raw_params(
        _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
        _v16(0.0, 10.0, 0.0))
    _par16 = Sketch.ellipse_params(
        _v16(0.0, 0.0, 0.0), _v16(10.0, 0.0, 0.0),
        _v16(0.0, 20.0, 0.0))
    check("r18s16_ellipse_pure_agree",
          SCore.ellipse_minor_radius(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
              _v16(0.0, 10.0, 0.0)) == 10.0
          and Sketch.ellipse_minor_radius(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
              _v16(10.0, 0.0, 0.0)) is None
          and SCore.ellipse_minor_radius(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
              _v16(30.0, 5.0, 0.0)) == 5.0
          and _raw16[0] == _v16(0.0, 0.0, 0.0)
          and _raw16[1:] == (20.0, 10.0, 0.0)
          and _par16[1:] == (20.0, 10.0, 90.0)
          and SCore.ellipse_params(
              _v16(0.0, 0.0, 0.0), _v16(0.0, 0.0, 0.0),
              _v16(0.0, 10.0, 0.0)) is None)

    check("r18s16_ellipse_fields_points_agree",
          SCore.ellipse_phase1_fields(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0))
          == [("major", "Major", 20.0, "mm", True),
              ("angle", "Angle", 0.0, "deg", False)]
          and Sketch.ellipse_phase1_fields(
              _v16(0.0, 0.0, 0.0), _v16(0.0, 0.0, 0.0)) == []
          and SCore.ellipse_phase1_point(
              _v16(0.0, 0.0, 0.0), {"major": 30.0},
              _v16(20.0, 0.0, 0.0)) == _v16(30.0, 0.0, 0.0)
          and Sketch.ellipse_phase1_point(
              _v16(0.0, 0.0, 0.0), {"major": "x"},
              _v16(20.0, 0.0, 0.0)) is None
          and SCore.ellipse_phase2_fields(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
              _v16(0.0, 10.0, 0.0))
          == [("minor", "Minor", 10.0, "mm", True)]
          and Sketch.ellipse_phase2_fields(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
              _v16(10.0, 0.0, 0.0)) == []
          and SCore.ellipse_phase2_point(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
              {"minor": 8.0}, _v16(0.0, -5.0, 0.0))
          == _v16(0.0, -8.0, 0.0)
          and Sketch.ellipse_phase2_point(
              _v16(0.0, 0.0, 0.0), _v16(20.0, 0.0, 0.0),
              {}, _v16(3.0, 4.0, 0.0)) == _v16(3.0, 4.0, 0.0))

    check("r18s16_slot_pure_agree",
          SCore.slot_centers("center-to-center",
                             _v16(0.0, 0.0, 0.0),
                             _v16(40.0, 0.0, 0.0), 5.0)
          == (_v16(0.0, 0.0, 0.0), _v16(40.0, 0.0, 0.0))
          and Sketch.slot_centers("overall",
                                  _v16(0.0, 0.0, 0.0),
                                  _v16(40.0, 0.0, 0.0), 5.0)
          == (_v16(5.0, 0.0, 0.0), _v16(35.0, 0.0, 0.0))
          and SCore.slot_centers("center-to-end",
                                 _v16(0.0, 0.0, 0.0),
                                 _v16(40.0, 0.0, 0.0), 5.0)
          == (_v16(0.0, 0.0, 0.0), _v16(35.0, 0.0, 0.0))
          and Sketch.slot_centers("overall",
                                  _v16(0.0, 0.0, 0.0),
                                  _v16(8.0, 0.0, 0.0),
                                  5.0) is None
          and SCore.slot_centers("bogus", _v16(0.0, 0.0, 0.0),
                                 _v16(40.0, 0.0, 0.0),
                                 5.0) is None
          and SCore.slot_phase2_fields(_v16(0.0, 0.0, 0.0),
                                       _v16(40.0, 0.0, 0.0))
          == [("length", "Length", 40.0, "mm", True)]
          and Sketch.slot_phase2_point(_v16(0.0, 0.0, 0.0),
                                       {"length": 50.0},
                                       _v16(40.0, 0.0, 0.0))
          == _v16(50.0, 0.0, 0.0)
          and SCore.slot_phase3_radius(_v16(0.0, 0.0, 0.0),
                                       _v16(40.0, 0.0, 0.0),
                                       _v16(20.0, 6.0, 0.0))
          == 6.0
          and Sketch.slot_phase3_radius(_v16(0.0, 0.0, 0.0),
                                        _v16(40.0, 0.0, 0.0),
                                        _v16(20.0, 0.0, 0.0))
          is None
          and SCore.slot_phase3_fields(_v16(0.0, 0.0, 0.0),
                                       _v16(40.0, 0.0, 0.0),
                                       _v16(20.0, 6.0, 0.0))
          == [("width", "Width", 12.0, "mm", True)])

    _pts16 = SCore.polygon_points(_v16(0.0, 0.0, 0.0),
                                  10.0, 4, True)
    _pts16b = Sketch.polygon_points(_v16(0.0, 0.0, 0.0),
                                    10.0, 4, False)
    check("r18s16_polygon_pure_agree",
          len(_pts16) == 4
          and _pts16[0] == _v16(10.0, 0.0, 0.0)
          and abs(_pts16[1].y - 10.0) < 1e-9
          and len(_pts16b) == 4
          and abs(_pts16b[0].x - 10.0) < 1e-9
          and abs(_pts16b[0].y - 10.0) < 1e-9
          and SCore.polygon_points(_v16(0.0, 0.0, 0.0),
                                   10.0, 2, True) == []
          and SCore.polygon_fields(_v16(0.0, 0.0, 0.0),
                                   _v16(10.0, 0.0, 0.0))
          == [("radius", "Radius", 10.0, "mm", True)]
          and Sketch.polygon_point(_v16(0.0, 0.0, 0.0),
                                   {"radius": 25.0},
                                   _v16(10.0, 0.0, 0.0))
          == _v16(25.0, 0.0, 0.0)
          and SCore.polygon_point(_v16(0.0, 0.0, 0.0), {},
                                  _v16(10.0, 0.0, 0.0))
          == _v16(10.0, 0.0, 0.0))

    _doc16 = App.newDocument("R18S16")
    try:
        _ske16 = _doc16.addObject("Sketcher::SketchObject",
                                  "SketchEllipse")
        _el16 = SCore.add_ellipse(_ske16, _v16(0.0, 0.0, 0.0),
                                  _v16(20.0, 0.0, 0.0),
                                  _v16(0.0, 10.0, 0.0))
        _ske16b = _doc16.addObject("Sketcher::SketchObject",
                                   "SketchEllipseTyped")
        _elt16 = Sketch.add_ellipse(_ske16b,
                                    _v16(50.0, 50.0, 0.0),
                                    _v16(70.0, 50.0, 0.0),
                                    _v16(50.0, 60.0, 0.0),
                                    major=25.0, minor=8.0)
        check("r18s16_add_ellipse_agrees",
              _el16["kind"] == "ellipse" and _el16["geo"] == 0
              and _el16["major_line"] == 1
              and _el16["minor_line"] == 2
              and _el16["major"] == 20.0
              and _el16["minor"] == 10.0
              and _el16["origin"] is True
              and len(_ske16.Geometry) == 3
              and [c.Type for c in _ske16.Constraints]
              == ["Coincident", "InternalAlignment",
                  "InternalAlignment"]
              and _elt16["major"] == 25.0
              and _elt16["minor"] == 8.0
              and _elt16["origin"] is False
              and [(c.Type, c.Value)
                   for c in _ske16b.Constraints[2:]]
              == [("Distance", 25.0), ("Distance", 8.0)]
              and SCore.add_ellipse(_ske16b,
                                    _v16(0.0, 0.0, 0.0),
                                    _v16(0.0, 0.0, 0.0),
                                    _v16(0.0, 10.0, 0.0)) is None)

        _sks16 = _doc16.addObject("Sketcher::SketchObject",
                                  "SketchSlot")
        _sl16 = SCore.add_slot(_sks16, "center-to-center",
                               _v16(0.0, 0.0, 0.0),
                               _v16(40.0, 0.0, 0.0), 5.0)
        _sks16b = _doc16.addObject("Sketcher::SketchObject",
                                   "SketchSlotTyped")
        _slt16 = Sketch.add_slot(_sks16b, "overall",
                                 _v16(0.0, 0.0, 0.0),
                                 _v16(50.0, 0.0, 0.0), 5.0,
                                 length=50.0, width=10.0)
        check("r18s16_add_slot_agrees",
              _sl16["kind"] == "slot"
              and _sl16["centreline"] == 0
              and _sl16["arc1"] == 1 and _sl16["arc2"] == 2
              and _sl16["radius"] == 5.0
              and len(_sks16.Geometry) == 5
              and [c.Type for c in _sks16.Constraints]
              == ["Tangent"] * 4 + ["Equal", "Coincident",
                                     "Coincident"]
              and _slt16["c1"] == _v16(5.0, 0.0, 0.0)
              and _slt16["c2"] == _v16(45.0, 0.0, 0.0)
              and [(c.Type, c.Value)
                   for c in _sks16b.Constraints[-2:]]
              == [("Distance", 50.0), ("Radius", 5.0)]
              and SCore.add_slot(_sks16b, "overall",
                                 _v16(0.0, 0.0, 0.0),
                                 _v16(8.0, 0.0, 0.0),
                                 5.0) is None)

        _skp16 = _doc16.addObject("Sketcher::SketchObject",
                                  "SketchPolygon")
        _pg16 = SCore.add_polygon(_skp16, _v16(0.0, 0.0, 0.0),
                                  _v16(10.0, 0.0, 0.0), 6, True)
        _skp16b = _doc16.addObject("Sketcher::SketchObject",
                                   "SketchPolygonTyped")
        _pgt16 = Sketch.add_polygon(_skp16b,
                                    _v16(50.0, 50.0, 0.0),
                                    _v16(60.0, 50.0, 0.0), 5,
                                    False, radius=12.0)
        check("r18s16_add_polygon_agrees",
              _pg16["kind"] == "polygon"
              and _pg16["geos"] == [0, 1, 2, 3, 4, 5]
              and _pg16["circle"] == 6
              and _pg16["origin"] is True
              and len(_skp16.Geometry) == 7
              and [c.Type for c in _skp16.Constraints].count(
                  "Coincident") == 7
              and _pgt16["sides"] == 5
              and _pgt16["radius"] == 12.0
              and _pgt16["inscribed"] is False
              and (_skp16b.Constraints[-1].Type,
                   _skp16b.Constraints[-1].Value)
              == ("Distance", 12.0)
              and SCore.add_polygon(_skp16b,
                                    _v16(0.0, 0.0, 0.0),
                                    _v16(10.0, 0.0, 0.0), 2,
                                    True) is None)

        _skt16 = _doc16.addObject("Sketcher::SketchObject",
                                  "SketchText")
        _tx16 = SCore.add_text(_skt16, _v16(0.0, 0.0, 0.0),
                               "Hi", height=10.0)
        _font16 = Sketch.default_text_font()
        check("r18s16_add_text_and_refusals_agree",
              _tx16 is not None
              and _tx16["kind"] == "text"
              and _tx16["handle"] == 0
              and _tx16["text"] == "Hi"
              and _tx16["height"] == 10.0
              and _tx16["origin"] is True
              and _tx16["font"] == _font16
              and _font16 is not None
              and len(_skt16.Geometry) > 1
              and [c.Type for c in _skt16.Constraints]
              == ["Text", "Coincident"]
              and Sketch.add_text(_skt16,
                                  _v16(0.0, 0.0, 0.0),
                                  "  ") is None
              and SCore.add_text(_skt16, _v16(0.0, 0.0, 0.0),
                                 "Hi", height=0.0) is None)
    finally:
        App.closeDocument(_doc16.Name)

    # --- R-18 slice 17: S3 live-box values ---
    check("r18s17_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("rect_3point_phase1_fields",
                 "rect_3point_phase1_point",
                 "rect_3point_phase2_fields",
                 "rect_3point_phase2_point",
                 "rect_center_fields", "rect_center_corner",
                 "midline_fields", "midline_end"):
        check("r18s17_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s17_all_moved_names_identity",
          len(MOVED_S17) == 8
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S17),
          "moved=%d" % len(MOVED_S17))

    _defined_s17 = [n for n in MOVED_S17
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s17_moved_defs_live_in_sketchcore",
          len(_defined_s17) == 8,
          "defined=%d" % len(_defined_s17))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s17_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S17 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S17
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s17_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s17(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s17_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s17(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s17_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s17_helpers_resolve_in_sketchcore_globals",
          SCore.rect_3point_phase1_fields.__globals__[
              "_math"] is SCore._math
          and SCore.rect_center_corner.__globals__[
              "App"] is SCore.App
          and SCore.midline_end.__globals__[
              "_math"] is SCore._math
          and all(getattr(SCore, n).__defaults__ is None
                  for n in MOVED_S17))

    check("r18s17_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch._s14b_constraint_icon.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch")
          and not hasattr(SCore, "slice_active"))

    _v17 = App.Vector
    check("r18s17_rect_3point_phase1_agree",
          SCore.rect_3point_phase1_fields(
              _v17(0.0, 0.0, 0.0), _v17(40.0, 0.0, 0.0))
          == [("length", "Length", 40.0, "mm", True),
              ("angle", "Angle", 0.0, "deg", True)]
          and Sketch.rect_3point_phase1_fields(
              _v17(0.0, 0.0, 0.0), _v17(0.0, 30.0, 0.0))
          == [("length", "Length", 30.0, "mm", True),
              ("angle", "Angle", 90.0, "deg", True)]
          and SCore.rect_3point_phase1_point(
              _v17(0.0, 0.0, 0.0),
              {"length": 50.0, "angle": 0.0},
              _v17(40.0, 0.0, 0.0)) == _v17(50.0, 0.0, 0.0)
          and abs(Sketch.rect_3point_phase1_point(
              _v17(0.0, 0.0, 0.0), {},
              _v17(30.0, 40.0, 0.0)).x - 30.0) < 1e-9)

    check("r18s17_rect_3point_phase2_agree",
          SCore.rect_3point_phase2_fields(
              _v17(0.0, 0.0, 0.0), _v17(40.0, 0.0, 0.0),
              _v17(10.0, 15.0, 0.0))
          == [("height", "Height", 15.0, "mm", True)]
          and Sketch.rect_3point_phase2_fields(
              _v17(0.0, 0.0, 0.0), _v17(40.0, 0.0, 0.0),
              _v17(10.0, -15.0, 0.0))
          == [("height", "Height", 15.0, "mm", True)]
          and SCore.rect_3point_phase2_point(
              _v17(0.0, 0.0, 0.0), _v17(40.0, 0.0, 0.0),
              {"height": 20.0}, _v17(10.0, 15.0, 0.0))
          == _v17(10.0, 20.0, 0.0)
          and Sketch.rect_3point_phase2_point(
              _v17(0.0, 0.0, 0.0), _v17(40.0, 0.0, 0.0),
              {}, _v17(10.0, 15.0, 0.0))
          == _v17(10.0, 15.0, 0.0))

    check("r18s17_rect_center_agree",
          SCore.rect_center_fields(
              _v17(10.0, 10.0, 0.0), _v17(30.0, 25.0, 0.0))
          == [("width", "W", 40.0, "mm", True),
              ("height", "H", 30.0, "mm", True)]
          and Sketch.rect_center_fields(
              _v17(10.0, 10.0, 0.0), _v17(-10.0, -5.0, 0.0))
          == [("width", "W", 40.0, "mm", True),
              ("height", "H", 30.0, "mm", True)]
          and SCore.rect_center_corner(
              _v17(10.0, 10.0, 0.0),
              {"width": 50.0, "height": 20.0},
              _v17(30.0, 25.0, 0.0)) == _v17(35.0, 20.0, 0.0)
          and Sketch.rect_center_corner(
              _v17(10.0, 10.0, 0.0), {},
              _v17(30.0, 25.0, 0.0)) == _v17(30.0, 25.0, 0.0))

    check("r18s17_midline_agree",
          SCore.midline_fields(
              _v17(10.0, 0.0, 0.0), _v17(30.0, 0.0, 0.0))
          == [("length", "Length", 40.0, "mm", True)]
          and Sketch.midline_fields(
              _v17(10.0, 0.0, 0.0), _v17(10.0, 15.0, 0.0))
          == [("length", "Length", 30.0, "mm", True)]
          and SCore.midline_end(
              _v17(10.0, 0.0, 0.0), {"length": 60.0},
              _v17(30.0, 0.0, 0.0)) == _v17(40.0, 0.0, 0.0)
          and Sketch.midline_end(
              _v17(10.0, 0.0, 0.0), {},
              _v17(30.0, 0.0, 0.0)) == _v17(30.0, 0.0, 0.0))

    check("r18s17_rect_3point_refusals_agree",
          SCore.rect_3point_phase2_fields(
              _v17(0.0, 0.0, 0.0), _v17(0.0, 0.0, 0.0),
              _v17(10.0, 15.0, 0.0)) == []
          and Sketch.rect_3point_phase2_point(
              _v17(0.0, 0.0, 0.0), _v17(0.0, 0.0, 0.0),
              {}, _v17(10.0, 15.0, 0.0)) is None
          and SCore.midline_end(
              _v17(10.0, 0.0, 0.0), {},
              _v17(10.0, 0.0, 0.0)) is None)

    _f17 = SCore.rect_3point_phase1_fields(
        _v17(0.0, 0.0, 0.0), _v17(30.0, 40.0, 0.0))
    _typed17 = {k: v for k, _l, v, _u, _e in _f17}
    _rt17 = Sketch.rect_3point_phase1_point(
        _v17(0.0, 0.0, 0.0), _typed17, _v17(30.0, 40.0, 0.0))
    _cf17 = Sketch.rect_center_fields(
        _v17(10.0, 10.0, 0.0), _v17(30.0, 25.0, 0.0))
    _ctyped17 = {k: v for k, _l, v, _u, _e in _cf17}
    check("r18s17_typed_roundtrip_agree",
          _f17[0][2] == 50.0
          and abs(_rt17.x - 30.0) < 1e-9
          and abs(_rt17.y - 40.0) < 1e-9
          and SCore.rect_center_corner(
              _v17(10.0, 10.0, 0.0), _ctyped17,
              _v17(30.0, 25.0, 0.0)) == _v17(30.0, 25.0, 0.0)
          and Sketch.midline_end(
              _v17(10.0, 0.0, 0.0),
              {"length": SCore.midline_fields(
                  _v17(10.0, 0.0, 0.0),
                  _v17(30.0, 0.0, 0.0))[0][2]},
              _v17(30.0, 0.0, 0.0)) == _v17(30.0, 0.0, 0.0))

    check("r18s17_quadrant_and_side_agree",
          SCore.rect_center_corner(
              _v17(10.0, 10.0, 0.0),
              {"width": 50.0, "height": 20.0},
              _v17(-10.0, -5.0, 0.0)) == _v17(-15.0, 0.0, 0.0)
          and Sketch.rect_3point_phase2_point(
              _v17(0.0, 0.0, 0.0), _v17(40.0, 0.0, 0.0),
              {"height": 20.0}, _v17(10.0, -15.0, 0.0))
          == _v17(10.0, -20.0, 0.0)
          and SCore.midline_end(
              _v17(10.0, 0.0, 0.0), {"length": 60.0},
              _v17(-10.0, 0.0, 0.0)) == _v17(-20.0, 0.0, 0.0))

    check("r18s17_bad_input_agree",
          SCore.rect_3point_phase1_fields(
              None, _v17(1.0, 1.0, 0.0)) == []
          and Sketch.rect_3point_phase1_point(
              None, {}, _v17(1.0, 1.0, 0.0)) is None
          and SCore.rect_3point_phase2_fields(
              None, _v17(1.0, 0.0, 0.0),
              _v17(1.0, 1.0, 0.0)) == []
          and Sketch.rect_3point_phase2_point(
              None, _v17(1.0, 0.0, 0.0), {},
              _v17(1.0, 1.0, 0.0)) is None
          and SCore.rect_center_fields(
              None, _v17(1.0, 1.0, 0.0)) == []
          and Sketch.rect_center_corner(
              None, {}, _v17(1.0, 1.0, 0.0)) is None
          and SCore.midline_fields(
              None, _v17(1.0, 1.0, 0.0)) == []
          and Sketch.midline_end(
              None, {}, _v17(1.0, 1.0, 0.0)) is None
          and SCore.rect_center_fields(
              (10.0, 10.0, 0.0), (30.0, 25.0, 0.0))
          == [("width", "W", 40.0, "mm", True),
              ("height", "H", 30.0, "mm", True)])


    # --- R-18 slice 18: constraint grey-out ---
    check("r18s18_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("constraint_applicable",
                 "selection_refs_from_subelements",
                 "constraint_greyout"):
        check("r18s18_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s18_all_moved_names_identity",
          len(MOVED_S18) == 3
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S18),
          "moved=%d" % len(MOVED_S18))

    _defined_s18 = [n for n in MOVED_S18
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s18_moved_defs_live_in_sketchcore",
          len(_defined_s18) == 3,
          "defined=%d" % len(_defined_s18))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s18_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S18 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S18
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s18_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s18(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s18_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s18(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s18_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s18_helpers_resolve_in_sketchcore_globals",
          SCore.constraint_applicable.__globals__[
              "_s7_catalog_entry"] is SCore._s7_catalog_entry
          and SCore.constraint_applicable.__globals__[
              "_s7_build_constraints"]
          is SCore._s7_build_constraints
          and SCore.selection_refs_from_subelements.__globals__[
              "_s7_geo"] is SCore._s7_geo
          and SCore.constraint_greyout.__globals__[
              "modern_constraint_catalog"]
          is SCore.modern_constraint_catalog
          and all(getattr(SCore, n).__defaults__ is None
                  for n in MOVED_S18))

    check("r18s18_staying_code_stayed_in_sketch",
          Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch._s14b_constraint_icon.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore,
                          "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch")
          and not hasattr(SCore, "slice_active"))

    _doc18 = App.newDocument("R18S18")
    try:
        _sk18 = _doc18.addObject("Sketcher::SketchObject",
                                 "Sketch")
        _sk18.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _sk18.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 10.0, 0.0),
                              App.Vector(40.0, 10.0, 0.0)),
            False)
        _sk18.addGeometry(
            _Part.Circle(App.Vector(20.0, 30.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 5.0),
            False)
        _doc18.recompute()

        check("r18s18_refs_from_subelements_agree",
              SCore.selection_refs_from_subelements(
                  _sk18, ["Edge1", "Edge2"])
              == [("geo", 0), ("geo", 1)]
              and Sketch.selection_refs_from_subelements(
                  _sk18, ["Vertex1", "Vertex2", "Vertex3"])
              == [("point", (0, 1)), ("point", (0, 2)),
                  ("point", (1, 1))]
              and SCore.selection_refs_from_subelements(
                  _sk18, ["RootPoint"]) == [("point", (-1, 1))])

        check("r18s18_refs_junk_ignored_agree",
              SCore.selection_refs_from_subelements(
                  _sk18, ["Constraint1", "ExternalEdge1",
                          "H_Axis", "Edge99", "Vertex99",
                          None, 42, ""]) == []
              and Sketch.selection_refs_from_subelements(
                  _sk18, None) == []
              and Sketch.selection_refs_from_subelements(
                  _sk18, []) == [])

        check("r18s18_applicable_single_edge_agree",
              SCore.constraint_applicable(
                  _sk18, "horver", [("geo", 0)]) is True
              and Sketch.constraint_applicable(
                  _sk18, "fixed", [("geo", 0)]) is True
              and SCore.constraint_applicable(
                  _sk18, "perpendicular", [("geo", 0)])
              is False
              and Sketch.constraint_applicable(
                  _sk18, "coincident", [("geo", 0)]) is False)

        check("r18s18_applicable_two_edges_agree",
              all(SCore.constraint_applicable(
                      _sk18, k, [("geo", 0), ("geo", 1)])
                  for k in ("tangent", "equal",
                            "perpendicular", "parallel",
                            "colinear"))
              and not any(Sketch.constraint_applicable(
                      _sk18, k, [("geo", 0), ("geo", 1)])
                  for k in ("horver", "fixed", "coincident",
                            "midpoint", "concentric",
                            "symmetric")))

        check("r18s18_applicable_points_agree",
              SCore.constraint_applicable(
                  _sk18, "coincident",
                  [("point", (0, 1)), ("point", (1, 1))])
              is True
              and Sketch.constraint_applicable(
                  _sk18, "tangent",
                  [("point", (0, 1)), ("point", (1, 1))])
              is True
              and SCore.constraint_applicable(
                  _sk18, "equal",
                  [("point", (0, 1)), ("point", (1, 1))])
              is False)

        check("r18s18_applicable_permutation_refusals_agree",
              SCore.constraint_applicable(
                  _sk18, "perpendicular",
                  [("geo", 1), ("geo", 0)]) is True
              and Sketch.constraint_applicable(
                  _sk18, "curvature", []) is False
              and SCore.constraint_applicable(
                  _sk18, "nope", [("geo", 0)]) is False
              and Sketch.constraint_applicable(
                  _sk18, "horver",
                  [("geo", 0), ("geo", 1)]) is False)

        _all_on18 = {"horver": True, "coincident": True,
                     "tangent": True, "equal": True,
                     "perpendicular": True, "parallel": True,
                     "fixed": True, "midpoint": True,
                     "concentric": True, "colinear": True,
                     "symmetric": True, "curvature": False}
        check("r18s18_greyout_no_selection_agree",
              SCore.constraint_greyout(_sk18, []) == _all_on18
              and Sketch.constraint_greyout(_sk18, None)
              == _all_on18)

        check("r18s18_greyout_one_edge_agree",
              SCore.constraint_greyout(_sk18, ["Edge1"])
              == {"horver": True, "coincident": False,
                  "tangent": False, "equal": False,
                  "perpendicular": False, "parallel": False,
                  "fixed": True, "midpoint": False,
                  "concentric": False, "colinear": False,
                  "symmetric": False, "curvature": False}
              and Sketch.constraint_greyout(_sk18, ["Edge1"])
              == SCore.constraint_greyout(_sk18, ["Edge1"]))

        check("r18s18_greyout_two_edges_agree",
              Sketch.constraint_greyout(
                  _sk18, ["Edge1", "Edge2"])
              == {"horver": False, "coincident": False,
                  "tangent": True, "equal": True,
                  "perpendicular": True, "parallel": True,
                  "fixed": False, "midpoint": False,
                  "concentric": False, "colinear": True,
                  "symmetric": False, "curvature": False})

        check("r18s18_greyout_fallback_agree",
              SCore.constraint_greyout(_sk18, ["RootPoint"])
              == _all_on18
              and Sketch.constraint_greyout(
                  _sk18, ["Edge1", "Edge2", "Edge3"])
              == _all_on18
              and SCore.constraint_greyout(_sk18, ["Vertex1"])
              == _all_on18)

        check("r18s18_greyout_two_vertices_agree",
              Sketch.constraint_greyout(
                  _sk18, ["Vertex1", "Vertex3"])
              == {"horver": False, "coincident": True,
                  "tangent": True, "equal": False,
                  "perpendicular": False, "parallel": False,
                  "fixed": False, "midpoint": False,
                  "concentric": False, "colinear": False,
                  "symmetric": False, "curvature": False})

        check("r18s18_greyout_junk_selection_agree",
              SCore.constraint_greyout(
                  _sk18, ["Constraint1", "Edge99"])
              == _all_on18
              and Sketch.constraint_greyout(_sk18, [""])
              == _all_on18)
    finally:
        App.closeDocument(_doc18.Name)


    # --- R-18 slice 19: tangent-arc helpers ---
    check("r18s19_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in ("tangent_arc_params",
                 "tangent_arc_start_dir",
                 "add_tangent_arc_at"):
        check("r18s19_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s19_all_moved_names_identity",
          len(MOVED_S19) == 3
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S19),
          "moved=%d" % len(MOVED_S19))

    _defined_s19 = [n for n in MOVED_S19
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s19_moved_defs_live_in_sketchcore",
          len(_defined_s19) == 3,
          "defined=%d" % len(_defined_s19))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s19_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S19 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S19
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s19_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s19(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s19_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s19(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s19_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s19_helpers_resolve_in_sketchcore_globals",
          SCore.add_tangent_arc_at.__globals__[
              "tangent_arc_params"] is SCore.tangent_arc_params
          and SCore.add_tangent_arc_at.__globals__[
              "tangent_arc_start_dir"]
          is SCore.tangent_arc_start_dir
          and SCore.tangent_arc_params.__globals__[
              "_math"].__name__ == "math"
          and SCore.add_tangent_arc_at.__globals__[
              "Part"].__name__ == "Part"
          and SCore.add_tangent_arc_at.__globals__[
              "Sketcher"].__name__ == "Sketcher"
          and all(getattr(SCore, n).__defaults__ is None
                  for n in MOVED_S19))

    check("r18s19_staying_code_stayed_in_sketch",
          Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "finish_sketch")
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit"))

    def _vec19(v):
        return (round(v.x, 9), round(v.y, 9), round(v.z, 9))

    def _params19(got):
        if got is None:
            return None
        return (_vec19(got[0]), round(got[1], 9),
                round(got[2], 9), round(got[3], 9))

    check("r18s19_params_ccw_agree",
          _params19(SCore.tangent_arc_params(
              App.Vector(0.0, 0.0, 0.0), App.Vector(1.0, 0.0, 0.0),
              App.Vector(10.0, 10.0, 0.0)))
          == ((0.0, 10.0, 0.0), 10.0, -1.570796327, 0.0)
          and _params19(Sketch.tangent_arc_params(
              App.Vector(0.0, 0.0, 0.0), App.Vector(1.0, 0.0, 0.0),
              App.Vector(10.0, 10.0, 0.0)))
          == ((0.0, 10.0, 0.0), 10.0, -1.570796327, 0.0))

    check("r18s19_params_other_side_agree",
          _params19(SCore.tangent_arc_params(
              (0.0, 0.0, 0.0), (1.0, 0.0, 0.0),
              (10.0, -10.0, 0.0)))
          == ((0.0, -10.0, 0.0), 10.0, 1.570796327, 6.283185307)
          and _params19(Sketch.tangent_arc_params(
              (0.0, 0.0, 0.0), (5.0, 0.0, 0.0),
              (10.0, 10.0, 0.0)))
          == ((0.0, 10.0, 0.0), 10.0, -1.570796327, 0.0))

    check("r18s19_params_degenerate_agree",
          SCore.tangent_arc_params(
              (0.0, 0.0, 0.0), (1.0, 0.0, 0.0),
              (10.0, 0.0, 0.0)) is None
          and Sketch.tangent_arc_params(
              (0.0, 0.0, 0.0), (1.0, 0.0, 0.0),
              (0.0, 0.0, 0.0)) is None
          and SCore.tangent_arc_params(
              (0.0, 0.0, 0.0), (0.0, 0.0, 0.0),
              (10.0, 10.0, 0.0)) is None
          and Sketch.tangent_arc_params(
              "junk", (1.0, 0.0, 0.0),
              (10.0, 10.0, 0.0)) is None
          and SCore.tangent_arc_params(
              (0.0, 0.0, 0.0), None,
              (10.0, 10.0, 0.0)) is None)

    _doc19 = App.newDocument("R18S19")
    try:
        import math as _math19
        _sk19 = _doc19.addObject("Sketcher::SketchObject",
                                 "Sketch")
        _sk19.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _sk19.addGeometry(
            _Part.ArcOfCircle(
                _Part.Circle(App.Vector(0.0, 20.0, 0.0),
                             App.Vector(0.0, 0.0, 1.0), 10.0),
                0.0, _math19.pi / 2.0),
            False)
        _sk19.addGeometry(
            _Part.Circle(App.Vector(20.0, 30.0, 0.0),
                         App.Vector(0.0, 0.0, 1.0), 5.0),
            False)
        _doc19.recompute()

        def _dir19(got):
            if got is None:
                return None
            return (_vec19(got[0]), _vec19(got[1]))

        check("r18s19_start_dir_line_agree",
              _dir19(SCore.tangent_arc_start_dir(_sk19, 0, 1))
              == ((0.0, 0.0, 0.0), (-40.0, 0.0, 0.0))
              and _dir19(Sketch.tangent_arc_start_dir(
                  _sk19, 0, 2))
              == ((40.0, 0.0, 0.0), (40.0, 0.0, 0.0)))

        check("r18s19_start_dir_arc_agree",
              _dir19(SCore.tangent_arc_start_dir(_sk19, 1, 1))
              == ((10.0, 20.0, 0.0), (0.0, -10.0, 0.0))
              and _dir19(Sketch.tangent_arc_start_dir(
                  _sk19, 1, 2))
              == ((0.0, 30.0, 0.0), (-10.0, 0.0, 0.0)))

        check("r18s19_start_dir_refusals_agree",
              SCore.tangent_arc_start_dir(_sk19, 2, 1) is None
              and Sketch.tangent_arc_start_dir(
                  _sk19, 0, 3) is None
              and SCore.tangent_arc_start_dir(
                  _sk19, 99, 1) is None)

        _rec19 = SCore.add_tangent_arc_at(
            _sk19, 0, 2, App.Vector(50.0, 10.0, 0.0))
        check("r18s19_add_tangent_arc_at_agree",
              _rec19 is not None
              and _rec19["kind"] == "arc"
              and _rec19["geo"] == 3
              and _vec19(_rec19["center"]) == (40.0, 10.0, 0.0)
              and round(_rec19["radius"], 9) == 10.0
              and round(_rec19["a1"], 9) == -1.570796327
              and round(_rec19["a2"], 9) == 0.0
              and _vec19(_rec19["start"]) == (40.0, 0.0, 0.0)
              and _vec19(_rec19["end"]) == (50.0, 10.0, 0.0)
              and _rec19["prev_geo"] == 0)

        check("r18s19_add_constraint_recorded",
              len(_sk19.Geometry) == 4
              and [(c.Type, c.First, c.FirstPos,
                    c.Second, c.SecondPos)
                   for c in _sk19.Constraints]
              == [("Tangent", 0, 2, 3, 1)])

        check("r18s19_add_degenerate_refused_agree",
              Sketch.add_tangent_arc_at(
                  _sk19, 0, 2, App.Vector(50.0, 0.0, 0.0))
              is None
              and SCore.add_tangent_arc_at(
                  _sk19, 99, 2, App.Vector(50.0, 10.0, 0.0))
              is None
              and len(_sk19.Geometry) == 4)

        _sk19b = _doc19.addObject("Sketcher::SketchObject",
                                  "SketchB")
        _sk19b.addGeometry(
            _Part.LineSegment(App.Vector(0.0, 0.0, 0.0),
                              App.Vector(40.0, 0.0, 0.0)),
            False)
        _doc19.recompute()
        _rec19b = Sketch.add_tangent_arc(
            _sk19b, 0, App.Vector(50.0, 10.0, 0.0))
        check("r18s19_wrapper_staying_agree",
              _rec19b is not None
              and _rec19b["kind"] == "arc"
              and _rec19b["geo"] == 1
              and _vec19(_rec19b["center"]) == (40.0, 10.0, 0.0)
              and round(_rec19b["radius"], 9) == 10.0
              and _vec19(_rec19b["end"]) == (50.0, 10.0, 0.0))

        _sk19c = _doc19.addObject("Sketcher::SketchObject",
                                  "SketchC")
        _sk19c.addGeometry(
            _Part.ArcOfCircle(
                _Part.Circle(App.Vector(0.0, 20.0, 0.0),
                             App.Vector(0.0, 0.0, 1.0), 10.0),
                0.0, _math19.pi / 2.0),
            False)
        _doc19.recompute()
        _rec19c = Sketch.add_tangent_arc_at(
            _sk19c, 0, 1, App.Vector(20.0, 10.0, 0.0))
        check("r18s19_add_from_arc_endpoint_agree",
              _rec19c is not None
              and _rec19c["kind"] == "arc"
              and _rec19c["geo"] == 1
              and _vec19(_rec19c["center"]) == (20.0, 20.0, 0.0)
              and round(_rec19c["radius"], 9) == 10.0
              and _vec19(_rec19c["start"]) == (10.0, 20.0, 0.0)
              and _vec19(_rec19c["end"]) == (20.0, 10.0, 0.0))

        _fields19 = Sketch.arc_tangent_fields(
            App.Vector(40.0, 0.0, 0.0), App.Vector(1.0, 0.0, 0.0),
            App.Vector(50.0, 10.0, 0.0))
        check("r18s19_livebox_fields_agree",
              [(f[0], f[1], round(f[2], 9), f[3], f[4])
               for f in _fields19]
              == [("chord", "Chord", 14.142135624, "mm", True),
                  ("radius", "Radius", 10.0, "mm", False)])
    finally:
        App.closeDocument(_doc19.Name)


    # --- R-18 slice 20: S3 create cluster ---
    check("r18s20_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S20:
        check("r18s20_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s20_all_moved_names_identity",
          len(MOVED_S20) == 13
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S20),
          "moved=%d" % len(MOVED_S20))

    _defined_s20 = [n for n in MOVED_S20
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s20_moved_defs_live_in_sketchcore",
          len(_defined_s20) == 12,
          "defined=%d" % len(_defined_s20))

    check("r18s20_axis_constant_agree",
          Sketch.AXIS_SNAP_DEG == 3.0
          and SCore.AXIS_SNAP_DEG == 3.0
          and Sketch.AXIS_SNAP_DEG is SCore.AXIS_SNAP_DEG)

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s20_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S20 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S20
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s20_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s20(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s20_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s20(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s20_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s20_helpers_resolve_in_sketchcore_globals",
          SCore.add_chain_segment.__globals__[
              "snap_line_axis"] is SCore.snap_line_axis
          and SCore.add_tangent_arc.__globals__[
              "add_tangent_arc_at"] is SCore.add_tangent_arc_at
          and SCore.add_midpoint_line.__globals__[
              "midpoint_line_endpoints"]
          is SCore.midpoint_line_endpoints
          and SCore.snap_line_axis.__globals__[
              "_math"].__name__ == "math"
          and SCore.add_rectangle.__globals__[
              "Part"].__name__ == "Part"
          and SCore.add_rectangle.__globals__[
              "Sketcher"].__name__ == "Sketcher"
          and SCore.snap_to_origin.__defaults__
          == (SCore.ORIGIN_SNAP_MM,)
          and SCore.snap_line_axis.__defaults__ == (3.0,)
          and SCore.add_chain_segment.__defaults__ == (None,)
          and SCore.add_rectangle.__defaults__ == (None, False))

    check("r18s20_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "finish_sketch")
          and Sketch.Part.__name__ == "Part"
          and Sketch.Sketcher.__name__ == "Sketcher")

    def _vec20(v):
        if v is None:
            return None
        return (round(v.x, 9), round(v.y, 9), round(v.z, 9))

    def _vecs20(vs):
        if vs is None:
            return None
        return tuple(_vec20(v) for v in vs)

    def _cons20(sk):
        return [(c.Type, c.First, c.FirstPos, c.Second,
                 c.SecondPos, c.Third, c.ThirdPos)
                for c in sk.Constraints]

    def _geos20(sk):
        out = []
        for g in sk.Geometry:
            if hasattr(g, "StartPoint"):
                out.append((g.TypeId, _vec20(g.StartPoint),
                            _vec20(g.EndPoint)))
            elif hasattr(g, "X"):
                out.append((g.TypeId, round(g.X, 9),
                            round(g.Y, 9)))
            else:
                out.append((g.TypeId,))
        return out

    check("r18s20_snap_origin_agree",
          _vec20(SCore.snap_to_origin((1.0, 1.0, 0.0)))
          == (0.0, 0.0, 0.0)
          and _vec20(Sketch.snap_to_origin((10.0, 0.0, 0.0)))
          == (10.0, 0.0, 0.0)
          and _vec20(SCore.snap_to_origin(
              (5.0, 0.0, 0.0), tolerance=6.0)) == (0.0, 0.0, 0.0)
          and _vec20(Sketch.snap_to_origin(
              (5.0, 0.0, 0.0), tolerance=4.0)) == (5.0, 0.0, 0.0)
          and SCore.snap_to_origin("junk") is None
          and Sketch.snap_to_origin(None) is None)

    _axis20 = SCore.snap_line_axis((0, 0, 0), (40, 1, 0))
    _axis20b = Sketch.snap_line_axis((0, 0, 0), (1, 40, 0))
    _axis20c = SCore.snap_line_axis((0, 0, 0), (40, 40, 0))
    check("r18s20_snap_axis_agree",
          (_vec20(_axis20[0]), _axis20[1])
          == ((40.0, 0.0, 0.0), "horizontal")
          and (_vec20(_axis20b[0]), _axis20b[1])
          == ((0.0, 40.0, 0.0), "vertical")
          and (_vec20(_axis20c[0]), _axis20c[1])
          == ((40.0, 40.0, 0.0), None)
          and Sketch.snap_line_axis("junk", (1, 0, 0))
          == (None, None)
          and _vec20(SCore.snap_line_axis(
              (0, 0, 0), (40, 4, 0), tol_deg=10.0)[0])
          == (40.0, 0.0, 0.0)
          and Sketch.snap_line_axis((0, 0, 0), (40, 4, 0))[1]
          is None)

    check("r18s20_rect_corners_2_3_agree",
          _vecs20(SCore.rect_corners_2point(
              (10, 10, 0), (50, 40, 0)))
          == ((10.0, 10.0, 0.0), (50.0, 10.0, 0.0),
              (50.0, 40.0, 0.0), (10.0, 40.0, 0.0))
          and _vecs20(Sketch.rect_corners_3point(
              (0, 0, 0), (40, 0, 0), (10, -30, 0)))
          == ((0.0, 0.0, 0.0), (40.0, 0.0, 0.0),
              (40.0, -30.0, 0.0), (0.0, -30.0, 0.0))
          and _vecs20(SCore.rect_corners_3point(
              (0, 0, 0), (30, 40, 0), (0, 40, 0)))
          == ((0.0, 0.0, 0.0), (30.0, 40.0, 0.0),
              (10.8, 54.4, 0.0), (-19.2, 14.4, 0.0))
          and Sketch.rect_corners_2point(
              (10, 10, 0), (10, 10, 0)) is None
          and SCore.rect_corners_3point(
              (0, 0, 0), (40, 0, 0), (10, 0, 0)) is None)

    check("r18s20_rect_center_midpoint_agree",
          _vecs20(SCore.rect_corners_center(
              (20, 20, 0), (50, 40, 0)))
          == ((-10.0, 0.0, 0.0), (50.0, 0.0, 0.0),
              (50.0, 40.0, 0.0), (-10.0, 40.0, 0.0))
          and Sketch.rect_corners_center(
              (20, 20, 0), (20, 40, 0)) is None
          and _vecs20(SCore.midpoint_line_endpoints(
              (20, 10, 0), (50, 10, 0)))
          == ((-10.0, 10.0, 0.0), (50.0, 10.0, 0.0))
          and _vecs20(Sketch.midpoint_line_endpoints(
              (0, 0, 0), (30, 40, 0)))
          == ((-30.0, -40.0, 0.0), (30.0, 40.0, 0.0))
          and SCore.midpoint_line_endpoints(
              (5, 5, 0), (5, 5, 0)) is None)

    _doc20 = App.newDocument("R18S20")
    try:
        def _sk20(name):
            sk = _doc20.addObject(
                "Sketcher::SketchObject", name)
            _doc20.recompute()
            return sk

        _chain20 = _sk20("Chain")
        _r20a = SCore.add_chain_segment(
            _chain20, (1.0, 1.0, 0.0), (40.0, 1.5, 0.0))
        check("r18s20_chain_segment_agree",
              _r20a is not None
              and _r20a["kind"] == "line"
              and _r20a["geo"] == 0
              and _vec20(_r20a["start"]) == (0.0, 0.0, 0.0)
              and _vec20(_r20a["end"]) == (40.0, 0.0, 0.0)
              and _r20a["axis"] == "horizontal"
              and _r20a["origin"] is True
              and _r20a["prev_geo"] is None
              and _cons20(_chain20)
              == [("Coincident", 0, 1, -1, 1, -2000, 0),
                  ("Horizontal", 0, 0, -2000, 0, -2000, 0)])

        _r20b = Sketch.add_chain_segment(
            _chain20, (40.0, 0.0, 0.0), (41.0, 40.0, 0.0),
            prev_geo=_r20a["geo"])
        check("r18s20_chain_second_refusals_agree",
              _r20b is not None
              and _r20b["geo"] == 1
              and _vec20(_r20b["end"]) == (40.0, 40.0, 0.0)
              and _r20b["axis"] == "vertical"
              and _r20b["prev_geo"] == 0
              and ("Coincident", 0, 2, 1, 1, -2000, 0)
              in _cons20(_chain20)
              and SCore.add_chain_segment(
                  _chain20, (10, 10, 0), (10, 10, 0)) is None
              and Sketch.add_chain_segment(
                  _chain20, "junk", (10, 10, 0)) is None
              and len(_chain20.Geometry) == 2)

        _r20c = Sketch.add_tangent_arc(
            _chain20, _r20b["geo"], App.Vector(60.0, 50.0, 0.0))
        check("r18s20_tangent_arc_wrapper_agree",
              _r20c is not None
              and _r20c["kind"] == "arc"
              and _r20c["geo"] == 2
              and _vec20(_r20c["center"]) == (52.5, 40.0, 0.0)
              and round(_r20c["radius"], 9) == 12.5
              and _vec20(_r20c["start"]) == (40.0, 40.0, 0.0)
              and _vec20(_r20c["end"]) == (60.0, 50.0, 0.0)
              and ("Tangent", 1, 2, 2, 1, -2000, 0)
              in _cons20(_chain20))

        _rest20 = _sk20("RestoreLine")
        _ra20 = SCore.add_chain_segment(
            _rest20, (0.0, 0.0, 0.0), (40.0, 0.0, 0.0))
        _rb20 = SCore.add_chain_segment(
            _rest20, (40.0, 0.0, 0.0), (40.0, 40.0, 0.0),
            prev_geo=_ra20["geo"])
        _before20 = (_geos20(_rest20), _cons20(_rest20))
        check("r18s20_restore_line_agree",
              Sketch.restore_chain_tail(_rest20, _rb20) == 1
              and (_geos20(_rest20), _cons20(_rest20))
              == _before20
              and SCore.restore_chain_tail(_rest20, None)
              is None)

        _rest20b = _sk20("RestoreArc")
        _rc20 = Sketch.add_chain_segment(
            _rest20b, (0.0, 0.0, 0.0), (40.0, 0.0, 0.0))
        _rd20 = Sketch.add_tangent_arc(
            _rest20b, _rc20["geo"], App.Vector(50.0, 10.0, 0.0))
        _before20b = (_geos20(_rest20b), _cons20(_rest20b))
        check("r18s20_restore_arc_agree",
              SCore.restore_chain_tail(_rest20b, _rd20) == 1
              and (_geos20(_rest20b), _cons20(_rest20b))
              == _before20b)

        _rect20 = _sk20("RectAxis")
        _rect20res = SCore.add_rectangle(
            _rect20, SCore.rect_corners_2point(
                (0, 0, 0), (50, 30, 0)))
        check("r18s20_rectangle_axis_agree",
              _rect20res == ([0, 1, 2, 3], [])
              and [c[0] for c in _cons20(_rect20)]
              == ["Coincident"] * 4
              + ["Horizontal", "Vertical",
                 "Horizontal", "Vertical"]
              and _geos20(_rect20)[0]
              == ("Part::GeomLineSegment", (0.0, 0.0, 0.0),
                  (50.0, 0.0, 0.0)))

        _rect20b = _sk20("RectRot")
        _rect20bres = Sketch.add_rectangle(
            _rect20b, Sketch.rect_corners_3point(
                (0, 0, 0), (30, 40, 0), (0, 40, 0)))
        check("r18s20_rectangle_rotated_agree",
              _rect20bres == ([0, 1, 2, 3], [])
              and [c[0] for c in _cons20(_rect20b)]
              == ["Coincident"] * 4
              + ["Parallel", "Parallel", "Perpendicular"])

        _rect20c = _sk20("RectCorner0")
        _rect20cres = Sketch.add_rectangle(
            _rect20c, Sketch.rect_corners_2point(
                (0, 0, 0), (50, 30, 0)), snap="corner0")
        _rect20d = _sk20("RectCenterPt")
        _rect20dres = SCore.add_rectangle(
            _rect20d, SCore.rect_corners_center(
                (20, 15, 0), (45, 30, 0)), center_point=True)
        _rect20e = _sk20("RectSnapCenter")
        _rect20eres = Sketch.add_rectangle(
            _rect20e, Sketch.rect_corners_center(
                (0, 0, 0), (25, 15, 0)), snap="center")
        check("r18s20_rectangle_snap_center_agree",
              _rect20cres == ([0, 1, 2, 3], [8])
              and _cons20(_rect20c)[-1]
              == ("Coincident", 0, 1, -1, 1, -2000, 0)
              and _rect20dres == ([0, 1, 2, 3], [8])
              and _cons20(_rect20d)[-1]
              == ("Symmetric", 0, 1, 2, 1, 4, 1)
              and bool(_rect20d.getConstruction(4))
              and _rect20eres == ([0, 1, 2, 3], [8, 9])
              and _cons20(_rect20e)[-1]
              == ("Coincident", 4, 1, -1, 1, -2000, 0))

        check("r18s20_rectangle_degenerate_agree",
              SCore.add_rectangle(_rect20e, None) is None
              and Sketch.add_rectangle(
                  _rect20e, [(0, 0, 0)] * 4) is None
              and SCore.add_rectangle(
                  _rect20e,
                  [(0, 0, 0), (10, 0, 0), (10, 10, 0)])
              is None
              and Sketch.add_rectangle(_rect20e, "junkjunk")
              is None)

        _pts20 = _sk20("Points")
        _pt20a = SCore.add_point(_pts20, (1.0, 0.5, 0.0))
        _pt20b = Sketch.add_point(_pts20, (30.0, 20.0, 0.0))
        check("r18s20_point_agree",
              _pt20a[0] == 0
              and _vec20(_pt20a[1]) == (0.0, 0.0, 0.0)
              and _pt20b[0] == 1
              and _vec20(_pt20b[1]) == (30.0, 20.0, 0.0)
              and _cons20(_pts20)
              == [("Coincident", 0, 1, -1, 1, -2000, 0)]
              and SCore.add_point(_pts20, "junk") is None
              and len(_pts20.Geometry) == 2)

        _mid20 = _sk20("MidLine")
        _mid20res = SCore.add_midpoint_line(
            _mid20, (20.0, 10.0, 0.0), (50.0, 10.0, 0.0))
        check("r18s20_midpoint_line_agree",
              _mid20res == (0, 1, [0])
              and _geos20(_mid20)
              == [("Part::GeomLineSegment", (-10.0, 10.0, 0.0),
                   (50.0, 10.0, 0.0)),
                  ("Part::GeomPoint", 20.0, 10.0)]
              and _cons20(_mid20)
              == [("Symmetric", 0, 1, 0, 2, 1, 1)]
              and bool(_mid20.getConstruction(1)))

        _mid20b = _sk20("MidLineOrigin")
        _mid20bres = Sketch.add_midpoint_line(
            _mid20b, (1.0, 0.0, 0.0), (40.0, 0.0, 0.0))
        _mid20geo = _mid20b.Geometry[0]
        check("r18s20_midpoint_line_origin_agree",
              _mid20bres == (0, None, [0])
              and _cons20(_mid20b)
              == [("Symmetric", 0, 1, 0, 2, -1, 1)]
              and abs(_mid20geo.StartPoint.x
                      + _mid20geo.EndPoint.x) < 1e-6
              and Sketch.add_midpoint_line(
                  _mid20b, (5, 5, 0), (5, 5, 0)) is None
              and len(_mid20b.Geometry) == 1)
    finally:
        App.closeDocument(_doc20.Name)


    # --- R-18 slice 21: S4 circles/arcs cluster ---
    check("r18s21_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S21:
        check("r18s21_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s21_all_moved_names_identity",
          len(MOVED_S21) == 21
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S21),
          "moved=%d" % len(MOVED_S21))

    _defined_s21 = [n for n in MOVED_S21
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s21_moved_defs_live_in_sketchcore",
          len(_defined_s21) == 21,
          "defined=%d" % len(_defined_s21))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s21_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S21 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S21
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s21_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s21(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s21_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s21(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s21_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s21_helpers_resolve_in_sketchcore_globals",
          SCore.add_circle_center_diameter.__globals__[
              "_add_circle_geo"] is SCore._add_circle_geo
          and SCore.add_circle_center_diameter.__globals__[
              "circle_center_diameter_params"]
          is SCore.circle_center_diameter_params
          and SCore.tangent_circle_candidates.__globals__[
              "_line_intersection"] is SCore._line_intersection
          and SCore.tangent_circle_center.__globals__[
              "tangent_circle_candidates"]
          is SCore.tangent_circle_candidates
          and SCore.arc_3point_params.__globals__[
              "circle_3point_params"]
          is SCore.circle_3point_params
          and SCore.add_arc_centerpoint.__globals__[
              "arc_center_params"] is SCore.arc_center_params
          and SCore._add_circle_geo.__globals__[
              "ORIGIN_SNAP_MM"] == SCore.ORIGIN_SNAP_MM
          and SCore.arc_center_sweep.__globals__[
              "_math"].__name__ == "math"
          and SCore.add_arc_3point.__globals__[
              "Part"].__name__ == "Part"
          and SCore.add_circle_2tangent.__globals__[
              "Sketcher"].__name__ == "Sketcher"
          and SCore._add_circle_geo.__defaults__ == (True,)
          and SCore.add_circle_center_diameter.__defaults__
          == (None,)
          and SCore.add_circle_2point.__defaults__ == (None,)
          and SCore.nearest_line_ref.__defaults__ == (2.0,)
          and SCore.add_arc_3point.__defaults__ == (None,)
          and SCore.arc_center_sweep.__defaults__ == (1.0,))

    check("r18s21_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "finish_sketch")
          and Sketch.Part.__name__ == "Part"
          and Sketch.Sketcher.__name__ == "Sketcher")

    def _vec21(v):
        if v is None:
            return None
        return (round(v.x, 9), round(v.y, 9), round(v.z, 9))

    def _pair21(got):
        if got is None:
            return None
        return (_vec21(got[0]), round(got[1], 9))

    def _cons21(sk):
        return [(c.Type, c.First, c.FirstPos, c.Second,
                 c.SecondPos, c.Third, c.ThirdPos,
                 round(c.Value, 9)) for c in sk.Constraints]

    def _geos21(sk):
        out = []
        for g in sk.Geometry:
            if hasattr(g, "StartPoint") and hasattr(g, "Center"):
                out.append((g.TypeId, _vec21(g.Center),
                            round(g.Radius, 9),
                            _vec21(g.StartPoint),
                            _vec21(g.EndPoint)))
            elif hasattr(g, "StartPoint"):
                out.append((g.TypeId, _vec21(g.StartPoint),
                            _vec21(g.EndPoint)))
            elif hasattr(g, "Center"):
                out.append((g.TypeId, _vec21(g.Center),
                            round(g.Radius, 9)))
            elif hasattr(g, "X"):
                out.append((g.TypeId, round(g.X, 9),
                            round(g.Y, 9)))
            else:
                out.append((g.TypeId,))
        return out

    def _rec21(rec):
        if rec is None:
            return None
        return tuple((k, _vec21(rec[k])
                      if hasattr(rec[k], "x")
                      else round(rec[k], 9)
                      if isinstance(rec[k], float)
                      else rec[k]) for k in sorted(rec))

    _pi21 = SCore._math.pi
    _l1_21 = (App.Vector(0, 0, 0), App.Vector(1, 0, 0))
    _l2_21 = (App.Vector(0, 0, 0), App.Vector(0, 1, 0))
    _lp_21 = (App.Vector(0, 20, 0), App.Vector(1, 0, 0))

    check("r18s21_circle_params_agree",
          _pair21(SCore.circle_center_diameter_params(
              (10, 10, 0), (40, 50, 0)))
          == ((10.0, 10.0, 0.0), 50.0)
          and _pair21(Sketch.circle_2point_params(
              (0, 0, 0), (40, 30, 0)))
          == ((20.0, 15.0, 0.0), 25.0)
          and _pair21(SCore.circle_3point_params(
              App.Vector(0, 0, 0), App.Vector(40, 0, 0),
              App.Vector(20, 20, 0)))
          == ((20.0, 0.0, 0.0), 20.0)
          and Sketch.circle_center_diameter_params(
              (10, 10, 0), (10, 10, 0)) is None
          and SCore.circle_2point_params(
              (5, 5, 0), (5, 5, 0)) is None
          and Sketch.circle_3point_params(
              App.Vector(0, 0, 0), App.Vector(20, 0, 0),
              App.Vector(40, 0, 0)) is None
          and SCore.circle_3point_params(
              (0, 0, 0), (40, 0, 0), (20, 20, 0)) is None)

    check("r18s21_tangent_candidates_agree",
          [_vec21(c) for c in
           SCore.tangent_circle_candidates(
               _l1_21, _l2_21, 10.0)]
          == [(-10.0, 10.0, 0.0), (10.0, 10.0, 0.0),
              (-10.0, -10.0, 0.0), (10.0, -10.0, 0.0)]
          and Sketch.tangent_circle_candidates(
              _l1_21, _l2_21, 0.0) == []
          and SCore.tangent_circle_candidates(
              "junk", _l2_21, 10.0) == []
          and Sketch.tangent_circle_candidates(
              _l1_21, _lp_21, 10.0) == [])

    check("r18s21_tangent_center_agree",
          _vec21(SCore.tangent_circle_center(
              _l1_21, _l2_21, 10.0, (30, 25, 0)))
          == (10.0, 10.0, 0.0)
          and _vec21(Sketch.tangent_circle_center(
              _l1_21, _l2_21, 10.0, (-30, 25, 0)))
          == (-10.0, 10.0, 0.0)
          and _vec21(SCore.tangent_circle_center(
              _l1_21, _lp_21, 10.0, (35, 3, 0)))
          == (35.0, 10.0, 0.0)
          and Sketch.tangent_circle_center(
              _l1_21, _lp_21, 9.0, (35, 3, 0)) is None
          and SCore.tangent_circle_center(
              _l1_21, _l2_21, "junk", (0, 0, 0)) is None)

    check("r18s21_tangent_preview_agree",
          _pair21(SCore.tangent_circle_preview(
              _l1_21, _l2_21, (30, 10, 0)))
          == ((20.0, 20.0, 0.0), 20.0)
          and _pair21(Sketch.tangent_circle_preview(
              _l1_21, _lp_21, (35, 3, 0)))
          == ((35.0, 10.0, 0.0), 10.0)
          and SCore.tangent_circle_preview(
              _l1_21, _l1_21, (10, 10, 0)) is None
          and Sketch.tangent_circle_preview(
              "junk", _l2_21, (0, 0, 0)) is None)

    _arc3_21 = SCore.arc_3point_params(
        (0, 0, 0), (40, 0, 0), (20, 20, 0))
    _arc3b_21 = Sketch.arc_3point_params(
        (0, 0, 0), (40, 0, 0), (20, -5, 0))
    check("r18s21_arc3_params_agree",
          _vec21(_arc3_21[0]) == (20.0, 0.0, 0.0)
          and round(_arc3_21[1], 9) == 20.0
          and round(_arc3_21[2], 9) == 0.0
          and round(_arc3_21[3], 9) == round(_pi21, 9)
          and _vec21(_arc3_21[4]) == (40.0, 0.0, 0.0)
          and _vec21(_arc3_21[5]) == (0.0, 0.0, 0.0)
          and _vec21(_arc3b_21[0]) == (20.0, 37.5, 0.0)
          and round(_arc3b_21[1], 9) == 42.5
          and round(_arc3b_21[2], 9) == -2.060753653
          and round(_arc3b_21[3], 9) == -1.080839001
          and SCore.arc_3point_params(
              (0, 0, 0), (40, 0, 0), (20, 0, 0)) is None
          and Sketch.arc_3point_params(
              "junk", (40, 0, 0), (20, 20, 0)) is None)

    check("r18s21_arc_end_apex_agree",
          _vec21(SCore.arc_3point_end(
              (0, 0, 0), {"chord": 30.0}, (40, 30, 0)))
          == (24.0, 18.0, 0.0)
          and _vec21(Sketch.arc_3point_end(
              (0, 0, 0), None, (40, 30, 0)))
          == (40.0, 30.0, 0.0)
          and SCore.arc_3point_end(
              (5, 5, 0), None, (5, 5, 0)) is None
          and _vec21(Sketch.arc_apex_from_radius(
              (0, 0, 0), (40, 0, 0), 25.0, (20, 10, 0)))
          == (20.0, 10.0, 0.0)
          and _vec21(SCore.arc_apex_from_radius(
              (0, 0, 0), (40, 0, 0), 25.0, (20, -10, 0)))
          == (20.0, -10.0, 0.0)
          and _vec21(Sketch.arc_apex_from_radius(
              (0, 0, 0), (40, 0, 0), 20.0, (20, 10, 0)))
          == (20.0, 20.0, 0.0)
          and SCore.arc_apex_from_radius(
              (0, 0, 0), (40, 0, 0), 19.0, (20, 10, 0))
          is None)

    _acp_21 = SCore.arc_center_params(
        (10, 10, 0), (40, 10, 0), _pi21 / 2)
    _acp2_21 = Sketch.arc_center_params(
        (10, 10, 0), (40, 10, 0), -_pi21 / 2)
    check("r18s21_arc_center_params_end_sweep_agree",
          _vec21(_acp_21[0]) == (10.0, 10.0, 0.0)
          and round(_acp_21[1], 9) == 30.0
          and round(_acp_21[2], 9) == 0.0
          and round(_acp_21[3], 9) == 1.570796327
          and round(_acp2_21[2], 9) == -1.570796327
          and round(_acp2_21[3], 9) == 0.0
          and SCore.arc_center_params(
              (10, 10, 0), (40, 10, 0), 0.0) is None
          and Sketch.arc_center_params(
              (10, 10, 0), (40, 10, 0), 2 * _pi21) is None
          and _vec21(SCore.arc_center_end(
              (10, 10, 0), (40, 10, 0), _pi21 / 2))
          == (10.0, 40.0, 0.0)
          and _vec21(Sketch.arc_center_end(
              (10, 10, 0), (40, 10, 0), -_pi21 / 2))
          == (40.0, 10.0, 0.0)
          and round(SCore.arc_center_sweep(
              (0, 0, 0), (40, 0, 0), (0, 40, 0)), 9)
          == 1.570796327
          and round(Sketch.arc_center_sweep(
              (0, 0, 0), (40, 0, 0), (0, 40, 0),
              direction=-1.0), 9) == -4.71238898
          and SCore.arc_center_sweep(
              (0, 0, 0), (40, 0, 0), (50, 0, 0)) is None)

    _doc21 = App.newDocument("R18S21")
    try:
        def _sk21(name):
            sk = _doc21.addObject(
                "Sketcher::SketchObject", name)
            _doc21.recompute()
            return sk

        _raw21 = _sk21("RawGeo")
        _raw21a = SCore._add_circle_geo(
            _raw21, (1.0, 1.0, 0.0), 15.0)
        _raw21b = Sketch._add_circle_geo(
            _raw21, (50.0, 40.0, 0.0), 10.0)
        _raw21c = SCore._add_circle_geo(
            _raw21, (1.0, 0.0, 0.0), 5.0, origin_snap=False)
        check("r18s21_raw_circle_geo_agree",
              (_raw21a, _raw21b, _raw21c) == (0, 1, 2)
              and _geos21(_raw21)
              == [("Part::GeomCircle", (0.0, 0.0, 0.0), 15.0),
                  ("Part::GeomCircle", (50.0, 40.0, 0.0), 10.0),
                  ("Part::GeomCircle", (1.0, 0.0, 0.0), 5.0)]
              and _cons21(_raw21)
              == [("Coincident", 0, 3, -1, 1, -2000, 0, 0.0)]
              and Sketch._add_circle_geo(
                  _raw21, (0, 0, 0), 0.0) is None
              and SCore._add_circle_geo(
                  _raw21, "junk", 5.0) is None
              and len(_raw21.Geometry) == 3)

        _ccd21 = _sk21("CenterDia")
        _ccd21a = SCore.add_circle_center_diameter(
            _ccd21, (20, 20, 0), (50, 20, 0))
        check("r18s21_circle_center_diameter_click_agree",
              _rec21(_ccd21a)
              == (("center", (20.0, 20.0, 0.0)),
                  ("diameter", 60.0), ("geo", 0),
                  ("kind", "circle"), ("origin", False),
                  ("radius", 30.0))
              and _cons21(_ccd21) == [])

        _ccd21b = Sketch.add_circle_center_diameter(
            _ccd21, (80, 20, 0), (90, 20, 0), diameter=50.0)
        _ccd21c = _sk21("CenterDiaOrigin")
        _ccd21d = SCore.add_circle_center_diameter(
            _ccd21c, (1, 1, 0), (31, 1, 0))
        check("r18s21_circle_center_diameter_typed_origin_agree",
              _rec21(_ccd21b)
              == (("center", (80.0, 20.0, 0.0)),
                  ("diameter", 50.0), ("geo", 1),
                  ("kind", "circle"), ("origin", False),
                  ("radius", 25.0))
              and _cons21(_ccd21)
              == [("Diameter", 1, 0, -2000, 0, -2000, 0, 50.0)]
              and _ccd21d["origin"] is True
              and _vec21(_ccd21d["center"]) == (0.0, 0.0, 0.0)
              and _cons21(_ccd21c)
              == [("Coincident", 0, 3, -1, 1, -2000, 0, 0.0)]
              and Sketch.add_circle_center_diameter(
                  _ccd21c, (20, 20, 0), (20, 20, 0)) is None
              and SCore.add_circle_center_diameter(
                  _ccd21c, (20, 20, 0), (50, 20, 0),
                  diameter=0.0) is None)

        _c2_21 = _sk21("TwoPoint")
        _c2_21a = Sketch.add_circle_2point(
            _c2_21, (0, 0, 0), (40, 30, 0))
        _c2_21b = SCore.add_circle_2point(
            _c2_21, (60, 0, 0), (100, 0, 0), diameter=40.0)
        check("r18s21_circle_2point_agree",
              _rec21(_c2_21a)
              == (("center", (20.0, 15.0, 0.0)),
                  ("diameter", 50.0), ("geo", 0),
                  ("kind", "circle"), ("origin", False),
                  ("radius", 25.0))
              and _c2_21b["geo"] == 1
              and _cons21(_c2_21)
              == [("Diameter", 1, 0, -2000, 0, -2000, 0, 40.0)]
              and Sketch.add_circle_2point(
                  _c2_21, (0, 60, 0), (40, 60, 0),
                  diameter=41.0) is None
              and SCore.add_circle_2point(
                  _c2_21, (5, 5, 0), (5, 5, 0)) is None
              and len(_c2_21.Geometry) == 2)

        _c3_21 = _sk21("ThreePoint")
        _c3_21a = SCore.add_circle_3point(
            _c3_21, App.Vector(0, 0, 0),
            App.Vector(40, 0, 0), App.Vector(20, 20, 0))
        check("r18s21_circle_3point_agree",
              _rec21(_c3_21a)
              == (("center", (20.0, 0.0, 0.0)),
                  ("diameter", 40.0), ("geo", 0),
                  ("kind", "circle"), ("origin", False),
                  ("radius", 20.0))
              and Sketch.add_circle_3point(
                  _c3_21, App.Vector(0, 0, 0),
                  App.Vector(20, 0, 0),
                  App.Vector(40, 0, 0)) is None
              and len(_c3_21.Geometry) == 1)

        _lines21 = _sk21("Lines")
        _g21a = _lines21.addGeometry(
            Sketch.Part.LineSegment(
                App.Vector(0, 0, 0), App.Vector(80, 0, 0)),
            False)
        _g21b = _lines21.addGeometry(
            Sketch.Part.LineSegment(
                App.Vector(0, 0, 0), App.Vector(0, 80, 0)),
            False)
        _g21c = _lines21.addGeometry(
            Sketch.Part.Circle(
                App.Vector(50, 50, 0), App.Vector(0, 0, 1),
                10.0), False)
        _doc21.recompute()
        _ld21 = SCore.line_point_dir(_lines21, _g21a)
        _ld21b = Sketch.line_point_dir(_lines21, _g21b)
        check("r18s21_line_dir_nearest_agree",
              (_vec21(_ld21[0]), _vec21(_ld21[1]))
              == ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
              and (_vec21(_ld21b[0]), _vec21(_ld21b[1]))
              == ((0.0, 0.0, 0.0), (0.0, 1.0, 0.0))
              and SCore.line_point_dir(_lines21, _g21c) is None
              and Sketch.line_point_dir(_lines21, 99) is None
              and SCore.nearest_line_ref(
                  _lines21, (30, 1, 0)) == (0, 1.0)
              and Sketch.nearest_line_ref(
                  _lines21, (1, 50, 0)) == (1, 1.0)
              and SCore.nearest_line_ref(
                  _lines21, (30, 10, 0)) is None
              and Sketch.nearest_line_ref(
                  _lines21, (30, 10, 0), tolerance=15.0)
              == (0, 10.0)
              and SCore.nearest_line_ref(
                  _lines21, "junk") is None)

        _ct21 = Sketch.add_circle_2tangent(
            _lines21, _g21a, _g21b, (10, 10, 0), 10.0)
        check("r18s21_circle_2tangent_agree",
              _rec21(_ct21)
              == (("center", (10.0, 10.0, 0.0)),
                  ("diameter", 20.0), ("geo", 3),
                  ("kind", "circle"), ("origin", False),
                  ("radius", 10.0), ("tangent_to", [0, 1]))
              and _cons21(_lines21)
              == [("Tangent", 3, 0, 0, 0, -2000, 0, 0.0),
                  ("Tangent", 3, 0, 1, 0, -2000, 0, 0.0)]
              and SCore.add_circle_2tangent(
                  _lines21, _g21a, _g21c, (10, 10, 0), 10.0)
              is None
              and Sketch.add_circle_2tangent(
                  _lines21, _g21a, _g21b, (10, 10, 0), 0.0)
              is None
              and len(_lines21.Geometry) == 4)

        _arc21 = _sk21("Arc3")
        _arc21a = SCore.add_arc_3point(
            _arc21, (0, 0, 0), (40, 0, 0), (20, 20, 0))
        check("r18s21_arc_3point_add_agree",
              _rec21(_arc21a)
              == (("a1", 0.0), ("a2", round(_pi21, 9)),
                  ("center", (20.0, 0.0, 0.0)),
                  ("end", (0.0, 0.0, 0.0)), ("geo", 0),
                  ("kind", "arc"), ("radius", 20.0),
                  ("snap", None), ("start", (40.0, 0.0, 0.0)))
              and _geos21(_arc21)
              == [("Part::GeomArcOfCircle", (20.0, 0.0, 0.0),
                   20.0, (40.0, 0.0, 0.0), (0.0, 0.0, 0.0))]
              and Sketch.add_arc_3point(
                  _arc21, (0, 0, 0), (40, 0, 0), (20, 0, 0))
              is None
              and len(_arc21.Geometry) == 1)

        _arc21b = _sk21("Arc3Snap")
        _pt21 = _arc21b.addGeometry(
            Sketch.Part.Point(App.Vector(20, 20, 0)), False)
        _doc21.recompute()
        _arc21c = Sketch.add_arc_3point(
            _arc21b, (0, 0, 0), (40, 0, 0), (20, 20, 0),
            snap_ref=(_pt21, 1))
        check("r18s21_arc_3point_snap_agree",
              _arc21c["geo"] == 1
              and _arc21c["snap"] == (0, 1)
              and _cons21(_arc21b)
              == [("PointOnObject", 0, 1, 1, 0, -2000, 0, 0.0)])

        _ac21 = _sk21("ArcCenter")
        _ac21a = SCore.add_arc_centerpoint(
            _ac21, (10, 10, 0), (40, 10, 0), _pi21 / 2)
        check("r18s21_arc_centerpoint_pos_agree",
              _rec21(_ac21a)
              == (("a1", 0.0), ("a2", 1.570796327),
                  ("center", (10.0, 10.0, 0.0)),
                  ("end", (10.0, 40.0, 0.0)), ("geo", 0),
                  ("kind", "arc"), ("radius", 30.0),
                  ("start", (40.0, 10.0, 0.0)))
              and _geos21(_ac21)
              == [("Part::GeomArcOfCircle", (10.0, 10.0, 0.0),
                   30.0, (40.0, 10.0, 0.0), (10.0, 40.0, 0.0))])

        _ac21b = Sketch.add_arc_centerpoint(
            _ac21, (80, 10, 0), (110, 10, 0), -_pi21 / 2)
        check("r18s21_arc_centerpoint_neg_degen_agree",
              _rec21(_ac21b)
              == (("a1", -1.570796327), ("a2", 0.0),
                  ("center", (80.0, 10.0, 0.0)),
                  ("end", (110.0, 10.0, 0.0)), ("geo", 1),
                  ("kind", "arc"), ("radius", 30.0),
                  ("start", (80.0, -20.0, 0.0)))
              and SCore.add_arc_centerpoint(
                  _ac21, (10, 10, 0), (40, 10, 0), 0.0) is None
              and len(_ac21.Geometry) == 2)
    finally:
        App.closeDocument(_doc21.Name)


    # --- R-18 slice 22: S4 live-box values cluster ---
    check("r18s22_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S22:
        check("r18s22_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s22_all_moved_names_identity",
          len(MOVED_S22) == 12
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S22),
          "moved=%d" % len(MOVED_S22))

    _defined_s22 = [n for n in MOVED_S22
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s22_moved_defs_live_in_sketchcore",
          len(_defined_s22) == 12,
          "defined=%d" % len(_defined_s22))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s22_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S22 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S22
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s22_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
               "Sketcher", "SketcherGui", "glob",
               "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s22(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s22_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s22(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s22_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s22_helpers_resolve_in_sketchcore_globals",
          SCore.circle_3point_phase2_fields.__globals__[
              "circle_3point_params"]
          is SCore.circle_3point_params
          and SCore.circle_2tangent_fields.__globals__[
              "tangent_circle_preview"]
          is SCore.tangent_circle_preview
          and SCore.arc_tangent_fields.__globals__[
              "tangent_arc_params"] is SCore.tangent_arc_params
          and SCore.arc_center_phase2_fields.__globals__[
              "_math"].__name__ == "math"
          and SCore.circle_center_fields.__globals__[
              "App"].__name__ == "FreeCAD"
          and all(getattr(SCore, n).__defaults__ is None
                  for n in MOVED_S22))

    check("r18s22_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "finish_sketch")
          and Sketch.Part.__name__ == "Part"
          and Sketch.Sketcher.__name__ == "Sketcher")

    def _vec22(v):
        if v is None:
            return None
        return (round(v.x, 9), round(v.y, 9), round(v.z, 9))

    def _fields22(got):
        return tuple((k, label, round(val, 9), unit, ed)
                     for k, label, val, unit, ed in got)

    _pi22 = SCore._math.pi
    _l1_22 = (App.Vector(0, 0, 0), App.Vector(1, 0, 0))
    _l2_22 = (App.Vector(0, 0, 0), App.Vector(0, 1, 0))
    _lp_22 = (App.Vector(0, 20, 0), App.Vector(1, 0, 0))

    check("r18s22_circle_center_fields_agree",
          _fields22(SCore.circle_center_fields(
              (10, 10, 0), (40, 50, 0)))
          == (("diameter", "Diameter", 100.0, "mm", True),
              ("radius", "Radius", 50.0, "mm", False))
          and _fields22(Sketch.circle_center_fields(
              (10, 10, 0), (10, 10, 0)))
          == (("diameter", "Diameter", 0.0, "mm", True),
              ("radius", "Radius", 0.0, "mm", False))
          and SCore.circle_center_fields(
              "junk", (1, 1, 0)) == [])

    check("r18s22_circle_center_point_agree",
          _vec22(SCore.circle_center_point(
              (10, 10, 0), {"diameter": 60.0}, (40, 50, 0)))
          == (28.0, 34.0, 0.0)
          and _vec22(Sketch.circle_center_point(
              (10, 10, 0), {"radius": 10.0}, (40, 50, 0)))
          == (16.0, 18.0, 0.0)
          and _vec22(SCore.circle_center_point(
              (0, 0, 0), {"diameter": 20.0, "radius": 99.0},
              (30, 40, 0))) == (6.0, 8.0, 0.0)
          and _vec22(Sketch.circle_center_point(
              (0, 0, 0), None, (30, 40, 0)))
          == (30.0, 40.0, 0.0)
          and _vec22(SCore.circle_center_point(
              (0, 0, 0), {}, (30, 40, 0))) == (30.0, 40.0, 0.0)
          and Sketch.circle_center_point(
              (5, 5, 0), {"diameter": 20.0}, (5, 5, 0)) is None
          and SCore.circle_center_point(
              "junk", None, (1, 1, 0)) is None
          and Sketch.circle_center_point(
              (0, 0, 0), {"diameter": "junk"},
              (30, 40, 0)) is None
          and SCore.circle_center_point(
              (0, 0, 0), {"radius": "junk"},
              (30, 40, 0)) is None)

    check("r18s22_circle_2point_fields_second_agree",
          _fields22(SCore.circle_2point_fields(
              (0, 0, 0), (40, 30, 0)))
          == (("diameter", "Diameter", 50.0, "mm", True),)
          and _fields22(Sketch.circle_2point_fields(
              (5, 5, 0), (5, 5, 0)))
          == (("diameter", "Diameter", 0.0, "mm", True),)
          and SCore.circle_2point_fields("junk", (1, 1, 0)) == []
          and _vec22(Sketch.circle_2point_second(
              (0, 0, 0), {"diameter": 25.0}, (40, 30, 0)))
          == (20.0, 15.0, 0.0)
          and _vec22(SCore.circle_2point_second(
              (0, 0, 0), None, (40, 30, 0))) == (40.0, 30.0, 0.0)
          and Sketch.circle_2point_second(
              (5, 5, 0), {"diameter": 10.0}, (5, 5, 0)) is None
          and SCore.circle_2point_second(
              (0, 0, 0), {"diameter": "junk"},
              (40, 30, 0)) is None)

    check("r18s22_circle_3point_phase2_fields_agree",
          _fields22(SCore.circle_3point_phase2_fields(
              App.Vector(0, 0, 0), App.Vector(40, 0, 0),
              App.Vector(20, 20, 0)))
          == (("diameter", "Diameter", 40.0, "mm", False),
              ("radius", "Radius", 20.0, "mm", False))
          and Sketch.circle_3point_phase2_fields(
              App.Vector(0, 0, 0), App.Vector(20, 0, 0),
              App.Vector(40, 0, 0)) == []
          and SCore.circle_3point_phase2_fields(
              (0, 0, 0), (40, 0, 0), (20, 20, 0)) == [])

    check("r18s22_circle_2tangent_fields_agree",
          _fields22(SCore.circle_2tangent_fields(
              _l1_22, _l2_22, (30, 10, 0)))
          == (("radius", "Radius", 20.0, "mm", True),)
          and _fields22(Sketch.circle_2tangent_fields(
              _l1_22, _lp_22, (35, 3, 0)))
          == (("radius", "Radius", 10.0, "mm", True),)
          and SCore.circle_2tangent_fields(
              _l1_22, _l1_22, (10, 10, 0)) == []
          and Sketch.circle_2tangent_fields(
              "junk", _l2_22, (0, 0, 0)) == [])

    check("r18s22_arc_phase1_fields_agree",
          _fields22(SCore.arc_3point_phase1_fields(
              (0, 0, 0), (40, 30, 0)))
          == (("chord", "Chord", 50.0, "mm", True),)
          and _fields22(Sketch.arc_3point_phase1_fields(
              (5, 5, 0), (5, 5, 0)))
          == (("chord", "Chord", 0.0, "mm", True),)
          and SCore.arc_3point_phase1_fields(
              "junk", (1, 1, 0)) == []
          and _fields22(Sketch.arc_center_phase1_fields(
              (10, 10, 0), (40, 50, 0)))
          == (("radius", "Radius", 50.0, "mm", True),)
          and _fields22(SCore.arc_center_phase1_fields(
              (10, 10, 0), (10, 10, 0)))
          == (("radius", "Radius", 0.0, "mm", True),)
          and Sketch.arc_center_phase1_fields(
              "junk", (1, 1, 0)) == [])

    check("r18s22_arc_center_start_agree",
          _vec22(SCore.arc_center_start(
              (10, 10, 0), {"radius": 25.0}, (40, 50, 0)))
          == (25.0, 30.0, 0.0)
          and _vec22(Sketch.arc_center_start(
              (10, 10, 0), None, (40, 50, 0)))
          == (40.0, 50.0, 0.0)
          and _vec22(SCore.arc_center_start(
              (10, 10, 0), {}, (40, 50, 0))) == (40.0, 50.0, 0.0)
          and Sketch.arc_center_start(
              (5, 5, 0), {"radius": 10.0}, (5, 5, 0)) is None
          and SCore.arc_center_start(
              (0, 0, 0), {"radius": "junk"}, (30, 40, 0)) is None)

    check("r18s22_arc_center_phase2_fields_agree",
          _fields22(SCore.arc_center_phase2_fields(
              (10, 10, 0), (40, 10, 0), _pi22 / 2))
          == (("radius", "Radius", 30.0, "mm", False),
              ("angle", "Angle", 90.0, "deg", True))
          and _fields22(Sketch.arc_center_phase2_fields(
              (10, 10, 0), (40, 10, 0), -_pi22 / 3))
          == (("radius", "Radius", 30.0, "mm", False),
              ("angle", "Angle", 60.0, "deg", True))
          and SCore.arc_center_phase2_fields(
              (10, 10, 0), (10, 10, 0), 1.0) == []
          and Sketch.arc_center_phase2_fields(
              (10, 10, 0), (40, 10, 0), "junk") == [])

    check("r18s22_arc_tangent_fields_agree",
          _fields22(SCore.arc_tangent_fields(
              (0, 0, 0), (1, 0, 0), (40, 0, 0)))
          == (("chord", "Chord", 40.0, "mm", True),)
          and _fields22(Sketch.arc_tangent_fields(
              App.Vector(0, 0, 0), App.Vector(1, 0, 0),
              App.Vector(30, 40, 0)))
          == (("chord", "Chord", 50.0, "mm", True),
              ("radius", "Radius", 31.25, "mm", False))
          and _fields22(SCore.arc_tangent_fields(
              (0, 0, 0), (1, 0, 0), (0, 0, 0)))
          == (("chord", "Chord", 0.0, "mm", True),)
          and Sketch.arc_tangent_fields(
              "junk", (1, 0, 0), (40, 0, 0)) == []
          and _fields22(SCore.arc_tangent_fields(
              (0, 0, 0), "junk", (40, 30, 0)))
          == (("chord", "Chord", 50.0, "mm", True),))

    check("r18s22_tangent_arc_end_agree",
          _vec22(SCore.tangent_arc_end(
              (0, 0, 0), (1, 0, 0), {"chord": 30.0}, (40, 30, 0)))
          == (24.0, 18.0, 0.0)
          and _vec22(Sketch.tangent_arc_end(
              (0, 0, 0), (1, 0, 0), None, (40, 30, 0)))
          == (40.0, 30.0, 0.0)
          and _vec22(SCore.tangent_arc_end(
              (0, 0, 0), (1, 0, 0), {}, (40, 30, 0)))
          == (40.0, 30.0, 0.0)
          and Sketch.tangent_arc_end(
              (5, 5, 0), (1, 0, 0), {"chord": 10.0},
              (5, 5, 0)) is None
          and SCore.tangent_arc_end(
              (0, 0, 0), (1, 0, 0), {"chord": "junk"},
              (40, 30, 0)) is None)


    # --- R-18 slice 23: S8b assumption-log cluster ---
    check("r18s23_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S23:
        check("r18s23_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s23_all_moved_names_identity",
          len(MOVED_S23) == 16
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S23),
          "moved=%d" % len(MOVED_S23))

    _defined_s23 = [n for n in MOVED_S23
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    check("r18s23_moved_defs_live_in_sketchcore",
          len(_defined_s23) == 11,
          "defined=%d" % len(_defined_s23))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s23_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S23 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S23
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s23_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
               "ModernDisplayGuidedCore",
               "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
              "Sketcher", "SketcherGui", "glob", "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s23(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s23_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s23(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s23_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    import ModernDisplayAssumptions as _Assump23
    check("r18s23_helpers_resolve_in_sketchcore_globals",
          SCore.find_constraint_by_signature.__globals__[
              "_constraint_signature"]
          is SCore._constraint_signature
          and SCore.doc_suppressed_rules.__globals__[
              "_Assumptions"] is _Assump23
          and SCore._Assumptions is _Assump23
          and Sketch._Assumptions is _Assump23
          and SCore.never_suppressed_rules.__globals__[
              "App"].__name__ == "FreeCAD"
          and SCore.is_rule_suppressed.__globals__[
              "suppression_scope"] is SCore.suppression_scope
          and SCore.find_constraint_by_signature.__defaults__
          == (None,)
          and SCore.revert_inference.__defaults__
          == ("Modern Assumption Undo",)
          and SCore.suppression_scopes.__defaults__
          == (None, None))

    check("r18s23_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "finish_sketch")
          and Sketch.Part.__name__ == "Part"
          and Sketch.Sketcher.__name__ == "Sketcher")

    check("r18s23_constants_agree",
          SCore.S8B_DOC_PROP == "ModernSuppressedRules"
          and SCore.S8B_PARAM_GROUP
          == "User parameter:BaseApp/Preferences/Mod/"
             "ModernDisplay"
          and SCore.S8B_PARAM_KEY == "SuppressedRules"
          and SCore.S8B_LEVELS
          == ("once", "feature", "document", "never")
          and SCore.S8B_LEVELS is _Assump23.LEVELS
          and SCore.S8B_LEVEL_LABELS is _Assump23.LEVEL_LABELS
          and Sketch.S8B_LEVEL_LABELS["document"] == "this part")

    _doc23 = App.newDocument("r18s23")
    try:
        check("r18s23_doc_store_agree",
              SCore.doc_suppressed_rules(_doc23) == []
              and Sketch.doc_suppressed_rules(None) == []
              and SCore.doc_suppress_rule(
                  _doc23, "snap-r18s23") is True
              and Sketch.doc_suppressed_rules(_doc23)
              == ["snap-r18s23"]
              and SCore.doc_suppress_rule(
                  _doc23, "snap-r18s23") is True
              and Sketch.doc_suppressed_rules(_doc23)
              == ["snap-r18s23"]
              and SCore.doc_suppress_rule(None, "x") is False
              and Sketch.doc_unsuppress_rule(
                  _doc23, "snap-r18s23") is True
              and SCore.doc_suppressed_rules(_doc23) == [])

        SCore.doc_suppress_rule(_doc23, "snap-r18s23")
        check("r18s23_scopes_agree",
              SCore.suppression_scopes(
                  "snap-r18s23", doc=_doc23) == ["document"]
              and Sketch.suppression_scope(
                  "snap-r18s23", doc=_doc23) == "document"
              and SCore.is_rule_suppressed(
                  "snap-r18s23", doc=_doc23) is True
              and Sketch.suppression_scope(
                  "snap-other", doc=_doc23) is None
              and SCore.is_rule_suppressed(
                  "snap-other", doc=_doc23) is False
              and Sketch.suppression_scopes(
                  "snap-feat", doc=_doc23,
                  session_suppressed={"snap-feat"})
              == ["feature"]
              and SCore.suppression_scope(
                  "snap-feat",
                  session_suppressed={"snap-feat"}) == "feature")
        Sketch.doc_unsuppress_rule(_doc23, "snap-r18s23")

        check("r18s23_never_store_agree",
              "snap-r18s23" not in SCore.never_suppressed_rules()
              and SCore.never_suppress_rule("snap-r18s23")
              is True
              and "snap-r18s23"
              in Sketch.never_suppressed_rules()
              and SCore.suppression_scopes(
                  "snap-r18s23", doc=_doc23,
                  session_suppressed={"snap-r18s23"})
              == ["never", "feature"]
              and Sketch.suppression_scope(
                  "snap-r18s23", doc=_doc23) == "never"
              and Sketch.never_unsuppress_rule("snap-r18s23")
              is True
              and "snap-r18s23"
              not in SCore.never_suppressed_rules()
              and SCore.is_rule_suppressed("snap-r18s23")
              is False)

        _sk23 = _doc23.addObject(
            "Sketcher::SketchObject", "S8b23")
        _g0_23 = _sk23.addGeometry(
            Sketch.Part.LineSegment(
                App.Vector(0, 0, 0), App.Vector(30, 0, 0)),
            False)
        _sk23.addGeometry(
            Sketch.Part.LineSegment(
                App.Vector(15, -20, 0), App.Vector(15, 20, 0)),
            False)
        _sk23.solve()
        _g4_23 = _sk23.addGeometry(
            Sketch.Part.LineSegment(
                App.Vector(30, 0, 0), App.Vector(45, 0, 0)),
            False)
        _res23 = Sketch.apply_snap_inference(
            _sk23,
            {"rule": "snap-endpoint", "kind": "endpoint",
             "refs": {"point": (_g0_23, 2)}}, _g4_23, 1)
        _sig23 = _res23["applied"][0]["signatures"][0]
        _idx23 = _res23["applied"][0]["indices"][0]
        check("r18s23_find_revert_agree",
              SCore.find_constraint_by_signature(
                  _sk23, _sig23, hint=_idx23) == _idx23
              and Sketch.find_constraint_by_signature(
                  _sk23, _sig23) == _idx23
              and SCore.find_constraint_by_signature(
                  _sk23,
                  ("Coincident", 99, 1, 98, 1, -2000, 0))
              is None
              and Sketch.find_constraint_by_signature(
                  None, _sig23) is None
              and SCore.find_constraint_by_signature(
                  _sk23, "junk") is None
              and Sketch.find_constraint_by_signature(
                  _sk23, _sig23, hint="junk") == _idx23
              and SCore.revert_inference(_sk23, _res23)
              == {"removed": 1, "missing": 0}
              and len(_sk23.Constraints) == 0
              and Sketch.revert_inference(_sk23, _res23)
              == {"removed": 0, "missing": 1}
              and SCore.revert_inference(_sk23, None)
              == {"removed": 0, "missing": 0}
              and Sketch.revert_inference(
                  _sk23, {"applied": [{"indices": [0]}]})
              == {"removed": 0, "missing": 1})
    finally:
        App.closeDocument(_doc23.Name)


    # --- R-18 slice 24: parameters / drag cluster ---
    check("r18s24_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S24:
        check("r18s24_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s24_all_moved_names_identity",
          len(MOVED_S24) == 29
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S24),
          "moved=%d" % len(MOVED_S24))

    _defined_s24 = [n for n in MOVED_S24
                    if callable(getattr(SCore, n))
                    and getattr(SCore, n).__module__
                    == "ModernDisplaySketchCore"]
    _alias_s24 = [n for n in MOVED_S24
                  if callable(getattr(SCore, n))
                  and getattr(SCore, n).__module__
                  == "ModernDisplayParameters"]
    check("r18s24_moved_defs_live_in_sketchcore",
          len(_defined_s24) == 11 and len(_alias_s24) == 13,
          "defined=%d aliases=%d"
          % (len(_defined_s24), len(_alias_s24)))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s24_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S24 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S24
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s24_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
              "ModernDisplayGuidedCore",
              "ModernDisplayParameters",
               "ModernDisplayRegistry", "Part",
              "Sketcher", "SketcherGui", "glob", "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s24(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s24_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s24(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s24_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    import ModernDisplayParameters as _Params24
    check("r18s24_helpers_resolve_in_sketchcore_globals",
          SCore.resolve_dimension_text.__globals__[
              "_Parameters"] is _Params24
          and SCore._Parameters is _Params24
          and Sketch._Parameters is _Params24
          and SCore.resolve_dimension_text.__globals__[
              "expression_is_shaped"]
          is _Params24.expression_is_shaped
          and SCore.resolve_dimension_text.__globals__[
              "parse_dimension_value"]
          is SCore.parse_dimension_value
          and SCore.resolve_dimension_text.__globals__[
              "parse_angle_value"] is SCore.parse_angle_value
          and SCore.bind_dimension_to_expression.__globals__[
              "dimension_is_driving"]
          is SCore.dimension_is_driving
          and SCore.bind_dimension_to_expression.__globals__[
              "dimension_current_value"]
          is SCore.dimension_current_value
          and SCore.bind_dimension_to_expression.__globals__[
              "edit_dimension"] is SCore.edit_dimension
          and SCore.bind_dimension_to_expression.__globals__[
              "_dimensional_constraint_type"]
          is SCore._dimensional_constraint_type
          and SCore.drag_live_values.__globals__[
              "_math"].__name__ == "math"
          and SCore.drag_live_values.__globals__[
              "App"].__name__ == "FreeCAD"
          and SCore.apply_rect_exact_dims.__globals__[
              "nearest_point_ref"] is SCore.nearest_point_ref
          and SCore.apply_line_exact_length.__globals__[
              "apply_dimension"] is SCore.apply_dimension
          and SCore.drag_live_values.__defaults__ is None
          and SCore.bind_dimension_to_expression.__defaults__
          is None)

    check("r18s24_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "finish_sketch")
          and Sketch.Part.__name__ == "Part"
          and Sketch.Sketcher.__name__ == "Sketcher")

    check("r18s24_constants_agree",
          SCore.PARAMETERS_OBJECT_NAME == "Parameters"
          and SCore.PARAMETERS_GROUP == "Parameters"
          and SCore.PARAMETER_UNITS == ("mm", "deg", "")
          and SCore.PARAMETER_UNITS
          is _Params24.PARAMETER_UNITS
          and SCore.DRAG_TOOLS
          == ("Rectangle", "Line", "Arc")
          and Sketch._S14_CREATE_TOOLS
          == ("Line", "Rectangle", "Point", "MidpointLine",
              "Circle", "Arc", "Ellipse", "Slot", "Polygon",
              "Text", "Spline", "Centreline")
          and SCore.add_parameter is _Params24.add_parameter
          and Sketch._invalid_object_names
          is _Params24.invalid_object_names)

    def _v24(p):
        return None if p is None else (round(p.x, 6),
                                       round(p.y, 6),
                                       round(p.z, 6))

    def _round24(rows):
        return [(k, lab, round(val, 6), unit, ed)
                for (k, lab, val, unit, ed) in rows]

    check("r18s24_drag_values_agree",
          SCore.drag_live_values(
              "Rectangle", App.Vector(10, 20, 0),
              App.Vector(4, 55, 0))
          == [("width", "W", 6.0, "mm", True),
              ("height", "H", 35.0, "mm", True)]
          and _round24(Sketch.drag_live_values(
              "Line", App.Vector(0, 0, 0), App.Vector(3, 4, 0)))
          == [("length", "Length", 5.0, "mm", True),
              ("angle", "Angle", 53.130102, "deg", True)]
          and SCore.drag_live_values(
              "Arc", App.Vector(1, 1, 0), App.Vector(4, 5, 0))
          == [("chord", "Chord", 5.0, "mm", True)]
          and Sketch.drag_live_values(
              "Nope", App.Vector(0, 0, 0),
              App.Vector(1, 1, 0)) == []
          and SCore.drag_live_values("Line", "junk", None) == []
          and _round24(Sketch.drag_arc_apex_values(
              App.Vector(0, 0, 0), App.Vector(40, 0, 0),
              App.Vector(20, 20, 0)))
          == [("chord", "Chord", 40.0, "mm", False),
              ("radius", "Radius", 20.0, "mm", False)]
          and SCore.drag_arc_apex_values(
              App.Vector(0, 0, 0), App.Vector(40, 0, 0),
              App.Vector(20, 0, 0))
          == [("chord", "Chord", 40.0, "mm", False)]
          and Sketch.drag_arc_apex_values("junk", None, 3) == []
          and _v24(SCore.drag_commit_point(
              "Rectangle", App.Vector(10, 10, 0),
              {"width": 30.0}, App.Vector(0, 40, 0)))
          == (-20.0, 40.0, 0.0)
          and _v24(Sketch.drag_commit_point(
              "Line", App.Vector(0, 0, 0), {"length": 10.0},
              App.Vector(3, 4, 0))) == (6.0, 8.0, 0.0)
          and _v24(SCore.drag_commit_point(
              "Line", App.Vector(0, 0, 0), {"angle": 90.0},
              App.Vector(3, 4, 0))) == (0.0, 5.0, 0.0)
          and _v24(Sketch.drag_commit_point(
              "Arc", App.Vector(0, 0, 0), {"chord": 10.0},
              App.Vector(3, 4, 0))) == (6.0, 8.0, 0.0)
          and SCore.drag_commit_point(
              "Nope", App.Vector(0, 0, 0), {},
              App.Vector(1, 1, 0)) is None
          and Sketch.drag_commit_point(
              "Line", "junk", {}, None) is None)

    _doc24 = App.newDocument("r18s24")
    try:
        check("r18s24_parameters_agree",
              SCore.get_parameters_object(_doc24) is None
              and Sketch.list_parameters(_doc24) == []
              and SCore.add_parameter(
                  _doc24, "width", 25.0, "mm")["value"] == 25.0
              and Sketch.list_parameters(_doc24)[0]["name"]
              == "width"
              and SCore.is_valid_parameter_name("width") is True
              and Sketch.is_valid_parameter_name("9bad") is False
              and SCore.expression_is_shaped("=width * 2")
              is True
              and Sketch.expression_is_shaped("25 mm") is False
              and SCore.normalize_expression(
                  "=width * 2", _doc24)
              == "Parameters.width * 2"
              and Sketch.display_expression(
                  "Parameters.width * 2", _doc24) == "width * 2"
              and SCore.set_parameter_value(
                  _doc24, "width", 30.0) == 30.0
              and Sketch.get_parameters_object(_doc24) is not None
              and sorted(SCore._invalid_object_names(_doc24))
              == [])

        _sk24 = _doc24.addObject(
            "Sketcher::SketchObject", "Sketch24")
        _sk24.addGeometry(
            Sketch.Part.LineSegment(
                App.Vector(0, 0, 0), App.Vector(50, 0, 0)),
            False)
        _idx24 = _sk24.addConstraint(
            Sketch.Sketcher.Constraint("Distance", 0, 50.0))
        _doc24.recompute()

        def _raises24(fn, needle=None):
            try:
                fn()
            except Exception as exc:
                return needle is None or needle in str(exc)
            return False

        check("r18s24_dimension_bind_agree",
              SCore._dimensional_constraint_type(_sk24, _idx24)
              == "Distance"
              and Sketch._dimensional_constraint_type(_sk24, 99)
              is None
              and SCore.dimension_expression(_sk24, _idx24)
              is None
              and Sketch.resolve_dimension_text(
                  "42 mm", _sk24, "mm") == ("value", 42.0)
              and SCore.resolve_dimension_text(
                  "=width * 2", _sk24, "mm")
              == ("expression", "Parameters.width * 2", 60.0)
              and Sketch.resolve_dimension_text(
                  "width", _sk24, "mm")
              == ("expression", "Parameters.width", 30.0)
              and _raises24(
                  lambda: SCore.resolve_dimension_text(
                      "=nosuch * 2", _sk24, "mm"), "nosuch")
              and _raises24(
                  lambda: Sketch.resolve_dimension_text(
                      "junk!!", _sk24, "mm"))
              and SCore.bind_dimension_to_expression(
                  _sk24, _idx24, "=width * 2") == 60.0
              and _sk24.Constraints[_idx24].Value == 60.0
              and Sketch.dimension_expression(_sk24, _idx24)
              == "Parameters.width * 2"
              and SCore.find_parameter_references(
                  _doc24, "width")
              == [("Sketch24", "Constraints[0]")]
              and Sketch.set_parameter_value(
                  _doc24, "width", 20.0) == 20.0
              and _doc24.recompute() is not None
              and _sk24.Constraints[_idx24].Value == 40.0
              and SCore.unbind_dimension(_sk24, _idx24) == 40.0
              and Sketch.dimension_expression(_sk24, _idx24)
              is None
              and Sketch.rename_parameter(
                  _doc24, "width", "w2")["name"] == "w2"
              and SCore.set_parameter_expression(
                  _doc24, "w2", "=10 mm + 5 mm")["value"] == 15.0
              and Sketch.delete_parameter(_doc24, "w2") is True
              and SCore.list_parameters(_doc24) == [])
    finally:
        App.closeDocument(_doc24.Name)

    _doc24b = App.newDocument("r18s24exact")
    try:
        _rsk24 = _doc24b.addObject(
            "Sketcher::SketchObject", "Rect24")
        _pts24 = [(0, 0), (40, 0), (40, 30), (0, 30)]
        for _i24 in range(4):
            _a24 = _pts24[_i24]
            _b24 = _pts24[(_i24 + 1) % 4]
            _rsk24.addGeometry(
                Sketch.Part.LineSegment(
                    App.Vector(_a24[0], _a24[1], 0),
                    App.Vector(_b24[0], _b24[1], 0)), False)
        for _i24 in range(4):
            _rsk24.addConstraint(
                Sketch.Sketcher.Constraint(
                    "Coincident", _i24, 2, (_i24 + 1) % 4, 1))
        _doc24b.recompute()
        _rect24 = SCore.apply_rect_exact_dims(
            _rsk24, App.Vector(0, 0, 0), App.Vector(40, 30, 0),
            44.0, 33.0)
        _lsk24 = _doc24b.addObject(
            "Sketcher::SketchObject", "Line24")
        _lg24 = _lsk24.addGeometry(
            Sketch.Part.LineSegment(
                App.Vector(0, 0, 0), App.Vector(30, 40, 0)),
            False)
        _doc24b.recompute()
        _li24 = Sketch.apply_line_exact_length(
            _lsk24, _lg24, 60.0)
        _ask24 = _doc24b.addObject(
            "Sketcher::SketchObject", "Arc24")
        _ag24 = _ask24.addGeometry(
            Sketch.Part.ArcOfCircle(
                Sketch.Part.Circle(
                    App.Vector(0, 0, 0), App.Vector(0, 0, 1),
                    25.0),
                0.0, 1.5707963267948966), False)
        _doc24b.recompute()
        _ai24 = SCore.apply_arc_exact_chord(
            _ask24, _ag24, 30.0)
        check("r18s24_exact_dims_agree",
              _rect24 == [4, 5]
              and [(c.Type, c.Value)
                   for c in _rsk24.Constraints
                   if c.Type in ("DistanceX", "DistanceY")]
              == [("DistanceX", 44.0), ("DistanceY", 33.0)]
              and _li24 == 0
              and _lsk24.Constraints[_li24].Type == "Distance"
              and _lsk24.Constraints[_li24].Value == 60.0
              and _ai24 == 0
              and _ask24.Constraints[_ai24].Type == "Distance"
              and _ask24.Constraints[_ai24].Value == 30.0
              and Sketch.apply_arc_exact_chord(
                  _ask24, 99, 30.0) is None)
    finally:
        App.closeDocument(_doc24b.Name)


    # --- R-18 slice 25: SK-H1 sketch-health cleanup cluster ---
    check("r18s25_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S25:
        check("r18s25_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s25_all_moved_names_identity",
          len(MOVED_S25) == 24
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S25),
          "moved=%d" % len(MOVED_S25))

    _defined_s25 = [n for n in MOVED_S25
                    if callable(getattr(SCore, n))]
    check("r18s25_moved_defs_live_in_sketchcore",
          len(_defined_s25) == 20
          and all(getattr(SCore, n).__module__
                  == "ModernDisplaySketchCore"
                  for n in _defined_s25),
          "defined=%d" % len(_defined_s25))

    sketch_defs = _top_level_defs(Sketch.__file__)
    check("r18s25_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S25 if n in sketch_defs],
          "leaked=%s" % [n for n in MOVED_S25
                         if n in sketch_defs])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree = _ast.parse(fh.read(), SCore.__file__)
    score_imports = []
    for node in _ast.walk(score_tree):
        if isinstance(node, _ast.Import):
            score_imports += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports.append(node.module)
    check("r18s25_sketchcore_never_imports_sketch",
          "ModernDisplaySketch" not in score_imports
          and "ModernDisplayGuided" not in score_imports
          and sorted(set(score_imports))
          == ["FreeCAD", "ModernDisplayAssumptions",
              "ModernDisplayGuidedCore",
              "ModernDisplayParameters",
              "ModernDisplayRegistry", "Part",
              "Sketcher", "SketcherGui", "glob", "itertools", "math"],
          "imports=%s" % sorted(set(score_imports)))

    ok, detail = _fresh_import_order_s25(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s25_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s25(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s25_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    import ModernDisplayRegistry as _Registry25
    check("r18s25_helpers_resolve_in_sketchcore_globals",
          SCore.sketch_health_enabled.__globals__[
              "_Registry"] is _Registry25
          and SCore._Registry is _Registry25
          and Sketch._Registry is _Registry25
          and SCore.sketch_health_enabled.__globals__[
              "S8B_PARAM_GROUP"] is SCore.S8B_PARAM_GROUP
          and SCore.cleanup_refusal.__globals__[
              "_describe_constraint"]
          is SCore._describe_constraint
          and SCore.dimension_anchor.__globals__[
              "_point_of_ref"] is SCore._point_of_ref
          and SCore.cleanup_sketch.__globals__[
              "sketch_health_state"]
          is SCore.sketch_health_state
          and SCore.cleanup_sketch.__defaults__
          == (SCore._SK_H1_MAX_PASSES,)
          and SCore.sketch_health_state.__defaults__
          == (True,)
          and SCore.health_readout.__defaults__ == (True,))

    check("r18s25_staying_code_stayed_in_sketch",
          Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch")
          and Sketch.Part.__name__ == "Part"
          and Sketch.Sketcher.__name__ == "Sketcher")

    check("r18s25_constants_agree",
          SCore._SK_H1_MAX_PASSES == 10
          and SCore._SK_H1_UNUSED_REF == -2000
          and SCore._SKETCH_HEALTH_PARAM_KEY
          == "SketchHealthEnabled"
          and SCore._SKETCH_HEALTH_PARAM_KEY
          == _Registry25.toggle("sketch_health")["param"]
          and SCore._GEOMETRY_FREE_DOF == {
              "LineSegment": 4, "Circle": 3,
              "ArcOfCircle": 5, "Ellipse": 5, "Point": 2}
          and SCore._fmt_num(44.0) == "44"
          and Sketch._fmt_num(1.5) == "1.5")

    _doc25 = App.newDocument("r18s25")
    try:
        _base25 = [("Coincident", 0, 2, 1, 1),
                   ("Coincident", 1, 2, 2, 1),
                   ("Coincident", 2, 2, 3, 1),
                   ("Coincident", 3, 2, 0, 1),
                   ("Horizontal", 0), ("Vertical", 1),
                   ("Horizontal", 2), ("Vertical", 3),
                   ("Coincident", 0, 1, -1, 1),
                   ("DistanceX", 0, 1, 0, 2, 44.0),
                   ("DistanceY", 1, 1, 1, 2, 44.0),
                   ("Radius", 4, 10.0),
                   ("DistanceX", -1, 1, 4, 3, 22.0),
                   ("DistanceY", -1, 1, 4, 3, 22.0)]
        _extras25 = [("Distance", 2, 44.0),
                     ("Distance", 3, 44.0),
                     ("DistanceX", 0, 1, 0, 2, 44.0),
                     ("Radius", 4, 10.0),
                     ("Horizontal", 2),
                     ("DistanceX", 2, 2, 2, 1, 44.0)]

        def _fixture25(name, extras=True, conflict=False):
            _sk = _doc25.addObject(
                "Sketcher::SketchObject", name)
            for _a, _b in (((0, 0), (44, 0)),
                           ((44, 0), (44, 44)),
                           ((44, 44), (0, 44)),
                           ((0, 44), (0, 0))):
                _sk.addGeometry(
                    Sketch.Part.LineSegment(
                        App.Vector(_a[0], _a[1], 0),
                        App.Vector(_b[0], _b[1], 0)), False)
            _sk.addGeometry(
                Sketch.Part.Circle(
                    App.Vector(22, 22, 0),
                    App.Vector(0, 0, 1), 10), False)
            for _args in _base25 + (_extras25 if extras
                                    else []):
                _sk.addConstraint(
                    Sketch.Sketcher.Constraint(*_args))
            if conflict:
                _sk.addConstraint(
                    Sketch.Sketcher.Constraint(
                        "DistanceX", 0, 1, 0, 2, 50.0))
            _sk.solve()
            return _sk

        _sk25 = _fixture25("Health25")
        _st25 = SCore.sketch_health_state(_sk25)
        check("r18s25_health_state_readout_agree",
              _st25["rc"] == -2 and _st25["dof"] == 0
              and _st25["redundant"] == [7, 10, 18]
              and Sketch.sketch_health_state(_sk25) == _st25
              and SCore.health_readout(_sk25)[1] is True
              and Sketch.health_readout(_sk25)
              == SCore.health_readout(_sk25)
              and SCore._unconstrained_geometries(_sk25)
              == []
              and Sketch._geometry_free_dof(_sk25, 4) == 3)

        def _anchor25(_sk, _i):
            _v = SCore.dimension_anchor(_sk, _i)
            return None if _v is None else (
                round(_v.x, 6), round(_v.y, 6),
                round(_v.z, 6))

        _rec25 = SCore._constraint_record(_sk25, 17)
        check("r18s25_anchor_describe_agree",
              _anchor25(_sk25, 9) == (22.0, 0.0, 0.0)
              and _anchor25(_sk25, 11) == (22.0, 22.0, 0.0)
              and Sketch.dimension_anchor(_sk25, 99) is None
              and SCore._describe_geometry(_sk25, 4)
              == "The circle, radius 10 mm"
              and Sketch._describe_geometry(
                  _sk25, 0, capital=False)
              == "line from (0, 0) to (44, 0)"
              and _rec25["description"]
              == "#18 Radius 10.0000 mm"
              and SCore._constraint_args_from_record(_rec25)
              == ("Radius", 4, 10.0)
              and Sketch._constraint_record_matches(
                  _sk25, 17, _rec25) is True
              and SCore._constraint_gloss(_sk25, _rec25)
              == "circle, radius 10 mm"
              and Sketch._find_cleanup_twin(_sk25, _rec25)
              == (12, "#12 Radius 10.0000 mm"))

        _res25 = SCore.cleanup_sketch(_sk25)
        check("r18s25_cleanup_agree",
              _res25["ok"] is True and _res25["passes"] == 3
              and len(_res25["removed"]) == 6
              and _res25["dof_before"] == 0
              and _res25["dof_after"] == 0
              and [r["description"]
                   for r in _res25["removed"]] == [
                  "#7 Horizontal",
                  "#10 DistanceX 44.0000 mm",
                  "#18 Radius 10.0000 mm",
                  "#15 DistanceX 44.0000 mm",
                  "#16 Horizontal",
                  "#15 DistanceX 44.0000 mm"]
              and Sketch.sketch_health_state(_sk25)["rc"] == 0
              and Sketch.cleanup_sketch(_sk25)["notice"]
              == "Nothing to clean up."
              and Sketch.health_readout(_sk25)[0]
              == "Fully fixed \u2014 nothing in this "
              "sketch can move.")

        _skc25 = _fixture25("Conflict25", extras=False,
                            conflict=True)
        _stc25 = Sketch.sketch_health_state(_skc25)
        _mock25 = {"rc": -5, "dof": 0, "redundant": [],
                   "conflicting": [], "partial": [],
                   "malformed": [3],
                   "fully_constrained": False,
                   "n_constraints": 5}
        check("r18s25_conflict_refusal_agree",
              _stc25["conflicting"] == [10, 15]
              and SCore._conflict_pair(
                  _skc25, _stc25["conflicting"]) == (10, 15)
              and Sketch.cleanup_sketch(_skc25)["ok"] is False
              and len(_skc25.Constraints) == 15
              and "broken" in SCore.cleanup_refusal(
                  _skc25, _mock25)
              and Sketch._short_refusal_reason(
                  _skc25, _mock25)
              == "Can't clean up \u2014 a constraint "
              "is broken."
              and SCore.health_readout(_skc25)[2]
              == "Can't clean up \u2014 2 dimensions "
              "disagree.")
    finally:
        App.closeDocument(_doc25.Name)

    # --- R-18 slice 26: Guided sketch helpers in GuidedCore --
    check("r18s26_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S26:
        check("r18s26_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s26_all_moved_names_identity",
          len(MOVED_S26) == 13
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S26),
          "moved=%d" % len(MOVED_S26))

    _defined_s26 = [n for n in MOVED_S26
                    if callable(getattr(Core, n))]
    check("r18s26_moved_defs_live_in_guidedcore",
          len(_defined_s26) == 13
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s26),
          "defined=%d" % len(_defined_s26))

    guided_defs26 = _top_level_defs(Guided.__file__)
    check("r18s26_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S26 if n in guided_defs26],
          "leaked=%s" % [n for n in MOVED_S26
                         if n in guided_defs26])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree26 = _ast.parse(fh.read(), Core.__file__)
    core_imports26 = []
    for node in _ast.walk(core_tree26):
        if isinstance(node, _ast.Import):
            core_imports26 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports26.append(node.module)
    check("r18s26_guidedcore_never_imports_guided",
          "ModernDisplayGuided" not in core_imports26
          and "ModernDisplaySketch" not in core_imports26
          and "SketcherGui" not in core_imports26
          and "FreeCADGui" not in core_imports26
          and sorted(set(core_imports26))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports26)))

    ok, detail = _fresh_import_order_s26(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s26_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s26(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s26_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s26_helpers_resolve_in_guidedcore_globals",
          Core.open_endpoints.__globals__["_open_end_records"]
          is Core._open_end_records
          and Core.nearest_gap_distance.__globals__[
              "open_gap_points"] is Core.open_gap_points
          and Core.mark_open_geometry_construction.__globals__[
              "open_gap_geometries"]
          is Core.open_gap_geometries
          and Core.planar_faces.__globals__[
              "_plane_base_feature"]
          is Core._plane_base_feature
          and Core.find_sketches.__defaults__ == (None,)
          and Core.planar_faces.__defaults__ == (None,))

    check("r18s26_staying_code_stayed_in_guided",
          Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.ensure_body.__module__
          == "ModernDisplayGuided"
          and Guided.active_body.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "ensure_body")
          and not hasattr(Core, "active_body"))

    _doc26 = App.newDocument("r18s26")
    try:
        _body26 = _doc26.addObject("PartDesign::Body", "Body")
        _doc26.recompute()
        check("r18s26_origin_planes_agree",
              [label for label, _o
               in Guided.origin_planes(_body26)]
              == ["XY plane", "XZ plane", "YZ plane"]
              and [label for label, _o
                   in Core.origin_planes(_body26)]
              == ["XY plane", "XZ plane", "YZ plane"]
              and Core.origin_planes(None) == []
              and Core.planar_faces(_body26) == []
              and Core._plane_base_feature(_body26, None)
              is _body26.Tip)

        _sk26 = _doc26.addObject(
            "Sketcher::SketchObject", "Sketch")
        _body26.addObject(_sk26)
        for _a, _b in (((0, 0), (10, 0)), ((10, 0), (10, 10)),
                       ((10, 10), (0, 10)), ((0, 10), (0, 0))):
            _sk26.addGeometry(
                _Part.LineSegment(
                    App.Vector(_a[0], _a[1], 0),
                    App.Vector(_b[0], _b[1], 0)), False)
        _sk26b = _doc26.addObject(
            "Sketcher::SketchObject", "Sketch2")
        _body26.addObject(_sk26b)
        for _a, _b in (((0, 0), (10, 0)), ((10, 0), (10, 10)),
                       ((0, 0), (0, 10)), ((20, 20), (30, 20))):
            _sk26b.addGeometry(
                _Part.LineSegment(
                    App.Vector(_a[0], _a[1], 0),
                    App.Vector(_b[0], _b[1], 0)), False)
        _sk26b.addGeometry(
            _Part.LineSegment(App.Vector(50, 50, 0),
                              App.Vector(60, 50, 0)), True)
        _doc26.recompute()
        check("r18s26_find_and_closure_agree",
              [o.Name for o in Guided.find_sketches(_doc26)]
              == ["Sketch", "Sketch2"]
              and [o.Name for o in Core.find_sketches(
                  _doc26, _body26)] == ["Sketch", "Sketch2"]
              and Guided.sketch_is_closed(_sk26) is True
              and Core.sketch_fully_closed(_sk26) is True
              and Guided.sketch_is_closed(_sk26b) is False
              and Core.sketch_fully_closed(_sk26b) is False
              and Core.open_endpoints(_sk26) == []
              and Core.nearest_gap_distance(_sk26) is None)

        check("r18s26_open_gap_agree",
              Guided.open_endpoints(_sk26b)
              == [(10.0, 10.0), (0.0, 10.0),
                  (20.0, 20.0), (30.0, 20.0)]
              and Core.open_gap_endpoints(_sk26b)
              == [(1, 2), (2, 2), (3, 1), (3, 2)]
              and Guided.open_gap_geometries(_sk26b)
              == [1, 2, 3]
              and [(round(pt.x, 3), round(pt.y, 3))
                   for pt in Core.open_gap_points(_sk26b)]
              == [(10.0, 10.0), (0.0, 10.0),
                  (20.0, 20.0), (30.0, 20.0)]
              and abs(Core.nearest_gap_distance(_sk26b)
                      - 10.0) < 1e-9
              and [(g, pos) for g, pos, _l, _gl
                   in Core._open_end_records(_sk26b)]
              == [(1, 2), (2, 2), (3, 1), (3, 2)])

        check("r18s26_mark_construction_agree",
              Core.mark_open_geometry_construction(_sk26) == []
              and Guided.mark_open_geometry_construction(
                  _sk26b) == [1, 2, 3]
              and [bool(_sk26b.getConstruction(i))
                   for i in range(len(_sk26b.Geometry))]
              == [False, True, True, True, True]
              and Core.open_endpoints(_sk26b)
              == [(0.0, 0.0), (10.0, 0.0)])

        _pad26 = _doc26.addObject("PartDesign::Pad", "Pad")
        _body26.addObject(_pad26)
        _pad26.Profile = _sk26
        _pad26.Length = 5.0
        _doc26.recompute()
        check("r18s26_planar_faces_agree",
              abs(_pad26.Shape.Volume - 500.0) < 1e-6
              and [label for label, _r
                   in Guided.planar_faces(_body26)]
              == ["Face %d of Pad" % i for i in range(1, 7)]
              and [label for label, _r
                   in Core.planar_faces(_body26, _pad26)]
              == ["Face %d of Pad" % i for i in range(1, 7)]
              and Core._plane_base_feature(_body26, _pad26)
              is _pad26)

        check("r18s26_junk_agree",
              Core.sketch_is_closed(None) is False
              and Guided.sketch_fully_closed(None) is False
              and Core._open_end_records(None) == []
              and Guided.open_endpoints(None) == []
              and Core.nearest_gap_distance(None) is None
              and Guided.mark_open_geometry_construction(
                  None) == []
              and Core.planar_faces(None) == [])
    finally:
        App.closeDocument(_doc26.Name)

    # --- R-18 slice 27: Guided document/Body helpers ---
    check("r18s27_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S27:
        check("r18s27_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s27_all_moved_names_identity",
          len(MOVED_S27) == 5
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S27),
          "moved=%d" % len(MOVED_S27))

    _defined_s27 = [n for n in MOVED_S27
                    if callable(getattr(Core, n))]
    check("r18s27_moved_defs_live_in_guidedcore",
          len(_defined_s27) == 5
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s27),
          "defined=%d" % len(_defined_s27))

    guided_defs27 = _top_level_defs(Guided.__file__)
    check("r18s27_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S27 if n in guided_defs27],
          "leaked=%s" % [n for n in MOVED_S27
                         if n in guided_defs27])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree27 = _ast.parse(fh.read(), Core.__file__)
    core_imports27 = []
    for node in _ast.walk(core_tree27):
        if isinstance(node, _ast.Import):
            core_imports27 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports27.append(node.module)
    check("r18s27_guidedcore_never_imports_guided",
          "ModernDisplayGuided" not in core_imports27
          and "ModernDisplaySketch" not in core_imports27
          and "SketcherGui" not in core_imports27
          and "FreeCADGui" not in core_imports27
          and sorted(set(core_imports27))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports27)))

    ok, detail = _fresh_import_order_s27(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s27_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s27(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s27_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s27_helpers_resolve_in_guidedcore_globals",
          Core.snapshot_live_doc.__globals__["doc_is_live"]
          is Core.doc_is_live
          and Core.feature_parent_body.__globals__[
              "get_bodies"] is Core.get_bodies
          and Core.ensure_document.__globals__["App"] is App
          and Core.doc_is_live.__globals__["App"] is App
          and all(getattr(Core, n).__defaults__ is None
                  for n in MOVED_S27))

    check("r18s27_staying_code_stayed_in_guided",
          Guided.active_body.__module__
          == "ModernDisplayGuided"
          and Guided.ensure_body.__module__
          == "ModernDisplayGuided"
          and Guided.active_body_explicit.__module__
          == "ModernDisplayGuided"
          and Guided.body_choice_ambiguous.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "active_body")
          and not hasattr(Core, "ensure_body")
          and not hasattr(Core, "active_body_explicit")
          and not hasattr(Core, "body_choice_ambiguous"))

    _doc27 = App.newDocument("r18s27")
    try:
        check("r18s27_ensure_and_live_agree",
              Guided.ensure_document() is _doc27
              and Core.ensure_document() is _doc27
              and Guided.doc_is_live(_doc27) is True
              and Core.doc_is_live(_doc27) is True)
        _body27 = _doc27.addObject("PartDesign::Body", "Body")
        _body27b = _doc27.addObject(
            "PartDesign::Body", "Body2")
        _sk27 = _doc27.addObject(
            "Sketcher::SketchObject", "Sketch")
        _body27.addObject(_sk27)
        for _a, _b in (((0, 0), (10, 0)), ((10, 0), (10, 10)),
                       ((10, 10), (0, 10)), ((0, 10), (0, 0))):
            _sk27.addGeometry(
                _Part.LineSegment(
                    App.Vector(_a[0], _a[1], 0),
                    App.Vector(_b[0], _b[1], 0)), False)
        _pad27 = _doc27.addObject("PartDesign::Pad", "Pad")
        _body27.addObject(_pad27)
        _pad27.Profile = _sk27
        _pad27.Length = 5.0
        _doc27.recompute()
        check("r18s27_bodies_and_parent_agree",
              [b.Name for b in Guided.get_bodies(_doc27)]
              == ["Body", "Body2"]
              and [b.Name for b in Core.get_bodies(_doc27)]
              == ["Body", "Body2"]
              and Guided.feature_parent_body(_pad27)
              is _body27
              and Core.feature_parent_body(_sk27) is _body27)
        check("r18s27_snapshot_agree",
              Guided.snapshot_live_doc(
                  {"_doc_obj": _doc27, "doc": _doc27.Name})
              is _doc27
              and Core.snapshot_live_doc(
                  {"doc": _doc27.Name}) is _doc27
              and Core.snapshot_live_doc(
                  {"doc": "NoSuchDoc27"}) is None)
        check("r18s27_junk_agree",
              Core.doc_is_live(None) is False
              and Guided.doc_is_live(object()) is False
              and Core.snapshot_live_doc(None) is None
              and Guided.snapshot_live_doc({}) is None
              and Core.feature_parent_body(None) is None
              and Guided.feature_parent_body(object()) is None)
    finally:
        App.closeDocument(_doc27.Name)
    check("r18s27_stale_snapshot_agree",
          Core.doc_is_live(_doc27) is False
          and Guided.snapshot_live_doc(
              {"_doc_obj": _doc27, "doc": "r18s27"}) is None)
    _doc27b = App.newDocument("r18s27")
    try:
        check("r18s27_reopened_name_not_stale_doc",
              _doc27b is not _doc27
              and Core.snapshot_live_doc(
                  {"_doc_obj": _doc27, "doc": "r18s27"})
              is None
              and Guided.snapshot_live_doc(
                  {"doc": "r18s27"}) is _doc27b)
    finally:
        App.closeDocument(_doc27b.Name)

    # --- R-18 slice 28: Sketch plane-entries helper ---
    check("r18s28_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S28:
        check("r18s28_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s28_all_moved_names_identity",
          len(MOVED_S28) == 1
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S28),
          "moved=%d" % len(MOVED_S28))

    _defined_s28 = [n for n in MOVED_S28
                    if callable(getattr(SCore, n))]
    check("r18s28_moved_defs_live_in_sketchcore",
          len(_defined_s28) == 1
          and all(getattr(SCore, n).__module__
                  == "ModernDisplaySketchCore"
                  for n in _defined_s28),
          "defined=%d" % len(_defined_s28))

    sketch_defs28 = _top_level_defs(Sketch.__file__)
    check("r18s28_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S28 if n in sketch_defs28],
          "leaked=%s" % [n for n in MOVED_S28
                         if n in sketch_defs28])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree28 = _ast.parse(fh.read(), SCore.__file__)
    score_imports28 = []
    for node in _ast.walk(score_tree28):
        if isinstance(node, _ast.Import):
            score_imports28 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports28.append(node.module)
    check("r18s28_sketchcore_exact_imports",
          "ModernDisplaySketch" not in score_imports28
          and "ModernDisplayGuided" not in score_imports28
          and "FreeCADGui" not in score_imports28
          and sorted(set(score_imports28))
          == ["FreeCAD", "ModernDisplayAssumptions",
              "ModernDisplayGuidedCore",
              "ModernDisplayParameters",
              "ModernDisplayRegistry", "Part",
              "Sketcher", "SketcherGui", "glob", "itertools", "math"],
          "imports=%s" % sorted(set(score_imports28)))

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree28 = _ast.parse(fh.read(), Core.__file__)
    core_imports28 = []
    for node in _ast.walk(core_tree28):
        if isinstance(node, _ast.Import):
            core_imports28 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports28.append(node.module)
    check("r18s28_guidedcore_never_imports_sketch",
          "ModernDisplaySketch" not in core_imports28
          and "ModernDisplaySketchCore" not in core_imports28
          and "ModernDisplayGuided" not in core_imports28
          and sorted(set(core_imports28))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports28)))

    ok, detail = _fresh_import_order_s28(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s28_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s28(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    # Sketch-first legitimately pulls SketchCore (and with
    # it GuidedCore) in through the shim; only identity +
    # clean exit are required here.
    check("r18s28_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s28_helpers_resolve_in_sketchcore_globals",
          SCore._GuidedCore is Core
          and SCore.plane_entries.__globals__["_GuidedCore"]
          is Core
          and Core.origin_planes is Guided.origin_planes
          and Core.planar_faces is Guided.planar_faces
          and SCore.plane_entries.__defaults__ is None)

    check("r18s28_staying_code_stayed_in_sketch",
          Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    _doc28 = App.newDocument("r18s28")
    try:
        _body28 = _doc28.addObject("PartDesign::Body", "Body")
        _doc28.recompute()
        check("r18s28_plane_entries_no_tip_agree",
              [(label, obj.Name, sub) for label, (obj, sub)
               in Sketch.plane_entries(_doc28, _body28)]
              == [("XY plane", "XY_Plane", ""),
                  ("XZ plane", "XZ_Plane", ""),
                  ("YZ plane", "YZ_Plane", "")]
              and [(label, obj.Name, sub)
                   for label, (obj, sub)
                   in SCore.plane_entries(_doc28, _body28)]
              == [("XY plane", "XY_Plane", ""),
                  ("XZ plane", "XZ_Plane", ""),
                  ("YZ plane", "YZ_Plane", "")])
        _sk28 = _doc28.addObject(
            "Sketcher::SketchObject", "Sketch")
        _body28.addObject(_sk28)
        for _a, _b in (((0, 0), (10, 0)), ((10, 0), (10, 10)),
                       ((10, 10), (0, 10)), ((0, 10), (0, 0))):
            _sk28.addGeometry(
                _Part.LineSegment(
                    App.Vector(_a[0], _a[1], 0),
                    App.Vector(_b[0], _b[1], 0)), False)
        _pad28 = _doc28.addObject("PartDesign::Pad", "Pad")
        _body28.addObject(_pad28)
        _pad28.Profile = _sk28
        _pad28.Length = 5.0
        _doc28.recompute()
        _expected28 = (
            [("XY plane", "XY_Plane", ""),
             ("XZ plane", "XZ_Plane", ""),
             ("YZ plane", "YZ_Plane", "")]
            + [("Face %d of Pad" % i, "Pad", "Face%d" % i)
               for i in range(1, 7)])
        check("r18s28_plane_entries_agree",
              abs(_pad28.Shape.Volume - 500.0) < 1e-6
              and [(label, obj.Name, sub)
                   for label, (obj, sub)
                   in Sketch.plane_entries(_doc28, _body28)]
              == _expected28
              and [(label, obj.Name, sub)
                   for label, (obj, sub)
                   in SCore.plane_entries(_doc28, _body28)]
              == _expected28)
        check("r18s28_junk_agree",
              Sketch.plane_entries(None, None) == []
              and SCore.plane_entries(_doc28, None) == []
              and Sketch.plane_entries(_doc28, object()) == []
              and SCore.plane_entries(None, _body28)
              == Sketch.plane_entries(None, _body28))
    finally:
        App.closeDocument(_doc28.Name)

    # --- R-18 slice 29: Guided close-gaps helper ---
    check("r18s29_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S29:
        check("r18s29_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s29_all_moved_names_identity",
          len(MOVED_S29) == 1
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S29),
          "moved=%d" % len(MOVED_S29))

    _defined_s29 = [n for n in MOVED_S29
                    if callable(getattr(Core, n))]
    check("r18s29_moved_defs_live_in_guidedcore",
          len(_defined_s29) == 1
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s29),
          "defined=%d" % len(_defined_s29))

    guided_defs29 = _top_level_defs(Guided.__file__)
    check("r18s29_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S29 if n in guided_defs29],
          "leaked=%s" % [n for n in MOVED_S29
                         if n in guided_defs29])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree29 = _ast.parse(fh.read(), Core.__file__)
    core_imports29 = []
    for node in _ast.walk(core_tree29):
        if isinstance(node, _ast.Import):
            core_imports29 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports29.append(node.module)
    check("r18s29_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports29
          and "ModernDisplaySketch" not in core_imports29
          and "ModernDisplaySketchCore" not in core_imports29
          and "SketcherGui" not in core_imports29
          and "FreeCADGui" not in core_imports29
          and sorted(set(core_imports29))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports29)))

    ok, detail = _fresh_import_order_s29(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s29_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s29(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s29_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s29_helpers_resolve_in_guidedcore_globals",
          Core.close_gaps_by_coincidence.__globals__[
              "open_gap_endpoints"] is Core.open_gap_endpoints
          and Core.close_gaps_by_coincidence.__globals__[
              "Sketcher"] is Core.Sketcher
          and Core.Sketcher is not None
          and Guided.open_gap_endpoints is Core.open_gap_endpoints
          and Core.close_gaps_by_coincidence.__defaults__
          == (1e-4,))

    check("r18s29_staying_code_stayed_in_guided",
          Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.active_body.__module__
          == "ModernDisplayGuided"
          and Guided.ensure_body.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "active_body")
          and not hasattr(Core, "ensure_body"))

    _doc29 = App.newDocument("r18s29")
    try:
        def _make29(name, last):
            _sk = _doc29.addObject(
                "Sketcher::SketchObject", name)
            _pts = [(0, 0), (10, 0), (10, 10), (0, 10), last]
            for _p1, _p2 in zip(_pts, _pts[1:]):
                _sk.addGeometry(
                    _Part.LineSegment(
                        App.Vector(_p1[0], _p1[1], 0),
                        App.Vector(_p2[0], _p2[1], 0)), False)
            _doc29.recompute()
            return _sk
        _near_g = _make29("NearGuided", (0, 0.00005))
        _near_c = _make29("NearCore", (0, 0.00005))
        check("r18s29_near_gap_close_agree",
              Guided.close_gaps_by_coincidence(_near_g) == (1, 4)
              and Core.close_gaps_by_coincidence(_near_c)
              == (1, 4)
              and [c.Type for c in _near_g.Constraints]
              == ["Coincident"]
              and [c.Type for c in _near_c.Constraints]
              == ["Coincident"]
              and Guided.sketch_is_closed(_near_g)
              and Core.sketch_is_closed(_near_c)
              and Guided.close_gaps_by_coincidence(_near_g)
              == (0, 0)
              and Core.close_gaps_by_coincidence(_near_c)
              == (0, 0))
        _far_g = _make29("FarGuided", (0, 1.0))
        _far_c = _make29("FarCore", (0, 1.0))
        check("r18s29_far_gap_agree",
              Guided.close_gaps_by_coincidence(_far_g) == (0, 3)
              and Core.close_gaps_by_coincidence(_far_c)
              == (0, 3)
              and len(_far_g.Constraints) == 0
              and len(_far_c.Constraints) == 0)
        _closed29 = _make29("Closed29", (0, 0))
        check("r18s29_closed_and_junk_agree",
              Guided.close_gaps_by_coincidence(_closed29)
              == (0, 0)
              and Core.close_gaps_by_coincidence(_closed29)
              == (0, 0)
              and len(_closed29.Constraints) == 0
              and Guided.close_gaps_by_coincidence(None)
              == (0, 0)
              and Core.close_gaps_by_coincidence(None)
              == (0, 0)
              and Guided.close_gaps_by_coincidence(object())
              == (0, 0)
              and Core.close_gaps_by_coincidence(object())
              == (0, 0))
    finally:
        App.closeDocument(_doc29.Name)

    # --- R-18 slice 30: guided Pocket core helpers ---
    check("r18s30_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S30:
        check("r18s30_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s30_all_moved_names_identity",
          len(MOVED_S30) == 9
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S30),
          "moved=%d" % len(MOVED_S30))

    _defined_s30 = [n for n in MOVED_S30
                    if callable(getattr(Core, n))]
    check("r18s30_moved_defs_live_in_guidedcore",
          len(_defined_s30) == 8
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s30),
          "defined=%d" % len(_defined_s30))

    guided_defs30 = _top_level_defs(Guided.__file__)
    check("r18s30_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S30 if n in guided_defs30],
          "leaked=%s" % [n for n in MOVED_S30
                         if n in guided_defs30])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree30 = _ast.parse(fh.read(), Core.__file__)
    core_imports30 = []
    for node in _ast.walk(core_tree30):
        if isinstance(node, _ast.Import):
            core_imports30 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports30.append(node.module)
    check("r18s30_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports30
          and "ModernDisplaySketch" not in core_imports30
          and "ModernDisplaySketchCore" not in core_imports30
          and "SketcherGui" not in core_imports30
          and "FreeCADGui" not in core_imports30
          and sorted(set(core_imports30))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports30)))

    ok, detail = _fresh_import_order_s30(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s30_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s30(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s30_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s30_helpers_resolve_in_guidedcore_globals",
          Core.pocket_tool_shape_faces.__globals__[
              "pocket_cut_interval"] is Core.pocket_cut_interval
          and Core.pocket_tool_shape_faces.__globals__[
              "tool_shape_from_faces"]
          is Core.tool_shape_from_faces
          and Core.pocket_tool_shape_faces.__globals__[
              "App"] is Core.App
          and Core.pocket_tool_shape.__globals__[
              "profile_faces"] is Core.profile_faces
          and Core.pocket_tool_shape.__globals__[
              "pocket_tool_shape_faces"]
          is Core.pocket_tool_shape_faces
          and Core.pocket_removed_volume.__globals__[
              "_base_shape"] is Core._base_shape
          and Core.pocket_removed_volume.__globals__[
              "pocket_tool_shape"] is Core.pocket_tool_shape
          and Core.pocket_removed_volume_faces.__globals__[
              "pocket_tool_shape_faces"]
          is Core.pocket_tool_shape_faces
          and Core.two_lengths_refusal.__globals__[
              "TWO_DIMENSIONS_UNAVAILABLE"]
          is Core.TWO_DIMENSIONS_UNAVAILABLE
          and Core.pocket_cut_interval.__defaults__ == (None,)
          and Core.create_guided_pocket.__defaults__
          == (5.0, True))

    check("r18s30_staying_code_stayed_in_guided",
          Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "route_click_to_sketch_region"))

    check("r18s30_params_and_refusal_agree",
          Guided.pocket_params_for_interval(-5.0, 5.0)
          == ("Length", 10.0, 0.0, False, True)
          and Core.pocket_params_for_interval(0.0, 5.0)
          == ("Length", 5.0, 0.0, True, False)
          and Guided.pocket_params_for_interval(-5.0, 0.0)
          == ("Length", 5.0, 0.0, False, False)
          and Core.pocket_params_for_interval(-3.0, 5.0)
          == ("TwoLengths", 3.0, 5.0, False, False)
          and Guided.two_lengths_refusal("TwoLengths")
          is Guided.TWO_DIMENSIONS_UNAVAILABLE
          and Core.two_lengths_refusal("TwoLengths")
          is Core.TWO_DIMENSIONS_UNAVAILABLE
          and Guided.two_lengths_refusal("Length") is None
          and Core.two_lengths_refusal(None) is None)

    check("r18s30_cut_interval_agree",
          Guided.pocket_cut_interval(
              5.0, 0.0, "Length", False, False) == (-5.0, 0.0)
          and Core.pocket_cut_interval(
              5.0, 0.0, "Length", True, False) == (0.0, 5.0)
          and Guided.pocket_cut_interval(
              5.0, 0.0, "Length", False, True) == (-2.5, 2.5)
          and Core.pocket_cut_interval(
              5.0, 3.0, "Length", False, False,
              side="Two sides") == (-5.0, 3.0)
          and Guided.pocket_cut_interval(
              5.0, 3.0, "Length", True, False,
              side="Two sides") == (-3.0, 5.0)
          and Core.pocket_cut_interval(
              5.0, 0.0, "ThroughAll", True, False) is None
          and Guided.pocket_cut_interval(
              5.0, 3.0, "TwoLengths", False, False) is None)

    _face30 = _Part.Face(_Part.makePolygon([
        App.Vector(0, 0, 0), App.Vector(10, 0, 0),
        App.Vector(10, 10, 0), App.Vector(0, 10, 0),
        App.Vector(0, 0, 0)]))
    _normal30 = App.Vector(0, 0, 1)
    _origin30 = App.Vector(0, 0, 0)
    _box30 = _Part.makeBox(10.0, 10.0, 10.0)
    _tool_g30 = Guided.pocket_tool_shape_faces(
        [_face30], _normal30, _origin30, 5.0, reversed_=True)
    _tool_c30 = Core.pocket_tool_shape_faces(
        [_face30], _normal30, _origin30, 5.0, reversed_=False)
    _tool_t30 = Core.pocket_tool_shape_faces(
        [_face30], _normal30, _origin30, 5.0,
        type_="ThroughAll", reversed_=True, base_shape=_box30)
    check("r18s30_tool_shape_faces_agree",
          abs(_tool_g30.Volume - 500.0) < 1e-6
          and abs(_tool_g30.BoundBox.ZMin - 0.0) < 1e-6
          and abs(_tool_g30.BoundBox.ZMax - 5.0) < 1e-6
          and abs(_tool_c30.Volume - 500.0) < 1e-6
          and abs(_tool_c30.BoundBox.ZMin + 5.0) < 1e-6
          and abs(_tool_c30.BoundBox.ZMax - 0.0) < 1e-6
          and abs(_tool_t30.Volume - 1100.0) < 1e-6
          and abs(_tool_t30.BoundBox.ZMax - 11.0) < 1e-6)

    def _make30(doc_name, create):
        _doc = App.newDocument(doc_name)
        _body = _doc.addObject("PartDesign::Body", "Body")
        _sk = _doc.addObject("Sketcher::SketchObject", "Sketch")
        _body.addObject(_sk)
        _pts = [(0, 0), (10, 0), (10, 10), (0, 10), (0, 0)]
        for _p1, _p2 in zip(_pts, _pts[1:]):
            _sk.addGeometry(
                _Part.LineSegment(
                    App.Vector(_p1[0], _p1[1], 0),
                    App.Vector(_p2[0], _p2[1], 0)), False)
        _doc.recompute()
        _pad = Guided.create_guided_pad(_doc, _body, _sk, 10.0)
        return _doc, _body, _sk, _pad

    _doc30g, _body30g, _sk30g, _pad30g = _make30("r18s30g", None)
    _doc30c, _body30c, _sk30c, _pad30c = _make30("r18s30c", None)
    try:
        check("r18s30_removed_volume_agree",
              abs(_pad30g.Shape.Volume - 1000.0) < 1e-6
              and abs(Guided.pocket_removed_volume(
                  _body30g, _sk30g, None, 5.0,
                  reversed_=True) - 500.0) < 1e-6
              and abs(Core.pocket_removed_volume(
                  _body30c, _sk30c, None, 5.0,
                  reversed_=True) - 500.0) < 1e-6
              and abs(Guided.pocket_removed_volume(
                  _body30g, _sk30g, None, 5.0,
                  reversed_=False) - 0.0) < 1e-6
              and abs(Core.pocket_removed_volume(
                  _body30c, _sk30c, None, 5.0,
                  type_="ThroughAll",
                  reversed_=True) - 1000.0) < 1e-6
              and abs(Guided.pocket_tool_shape(
                  _sk30g, None, 5.0,
                  reversed_=True).Volume - 500.0) < 1e-6
              and abs(Core.pocket_tool_shape(
                  _sk30c, None, 5.0,
                  reversed_=True).Volume - 500.0) < 1e-6)
        _pocket_g30 = Guided.create_guided_pocket(
            _doc30g, _body30g, _sk30g, depth=5.0)
        _pocket_c30 = Core.create_guided_pocket(
            _doc30c, _body30c, _sk30c, depth=5.0)
        check("r18s30_create_guided_pocket_agree",
              _pocket_g30.Type == "Length"
              and _pocket_c30.Type == "Length"
              and abs(float(_pocket_g30.Length) - 5.0) < 1e-9
              and abs(float(_pocket_c30.Length) - 5.0) < 1e-9
              and bool(_pocket_g30.Reversed) is True
              and bool(_pocket_c30.Reversed) is True
              and abs(_pocket_g30.Shape.Volume - 500.0) < 1e-6
              and abs(_pocket_c30.Shape.Volume - 500.0) < 1e-6
              and _body30g.Tip is _pocket_g30
              and _body30c.Tip is _pocket_c30)
    finally:
        App.closeDocument(_doc30g.Name)
        App.closeDocument(_doc30c.Name)

    check("r18s30_junk_agree",
          Guided.pocket_tool_shape_faces(
              [], _normal30, _origin30, 5.0,
              reversed_=True) is None
          and Core.pocket_tool_shape_faces(
              [_face30], _normal30, _origin30, 0.0,
              reversed_=True) is None
          and Guided.pocket_tool_shape_faces(
              [_face30], _normal30, _origin30, 5.0,
              type_="ThroughAll", reversed_=True) is None
          and Core.pocket_removed_volume_faces(
              None, [_face30], _normal30, _origin30, 5.0,
              reversed_=True) is None
          and Guided.pocket_removed_volume(
              None, None, None, 5.0, reversed_=True) is None)

    # --- R-18 slice 31: guided pattern / mirror core helpers ---
    check("r18s31_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S31:
        check("r18s31_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s31_all_moved_names_identity",
          len(MOVED_S31) == 5
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S31),
          "moved=%d" % len(MOVED_S31))

    _defined_s31 = [n for n in MOVED_S31
                    if callable(getattr(Core, n))]
    check("r18s31_moved_defs_live_in_guidedcore",
          len(_defined_s31) == 5
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s31),
          "defined=%d" % len(_defined_s31))

    guided_defs31 = _top_level_defs(Guided.__file__)
    check("r18s31_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S31 if n in guided_defs31],
          "leaked=%s" % [n for n in MOVED_S31
                         if n in guided_defs31])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree31 = _ast.parse(fh.read(), Core.__file__)
    core_imports31 = []
    for node in _ast.walk(core_tree31):
        if isinstance(node, _ast.Import):
            core_imports31 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports31.append(node.module)
    check("r18s31_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports31
          and "ModernDisplaySketch" not in core_imports31
          and "ModernDisplaySketchCore" not in core_imports31
          and "SketcherGui" not in core_imports31
          and "FreeCADGui" not in core_imports31
          and sorted(set(core_imports31))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports31)))

    ok, detail = _fresh_import_order_s31(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s31_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s31(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s31_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    # The cluster reads no module global at all (builtins
    # only), so the pin is: every moved function's globals
    # are GuidedCore's namespace, plus the literal defaults.
    check("r18s31_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in MOVED_S31)
          and Core.create_guided_linear_pattern.__defaults__
          == ("Spacing", 10.0, 3, False)
          and Core.create_guided_polar_pattern.__defaults__
          == ("Extent", 360.0, 3, False)
          and Core.pattern_delta_volume.__defaults__ is None
          and Core.mirror_delta_volume.__defaults__ is None
          and Core.create_guided_mirror.__defaults__ is None)

    check("r18s31_staying_code_stayed_in_guided",
          Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "edit_snapshot_for_feature"))

    def _origin31(body, role):
        return [o for o in body.Origin.OriginFeatures
                if getattr(o, "Role", "") == role][0]

    def _rect31(doc, body, name, x0, y0, x1, y1):
        _sk = doc.addObject("Sketcher::SketchObject", name)
        body.addObject(_sk)
        _pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1),
                (x0, y0)]
        for _p1, _p2 in zip(_pts, _pts[1:]):
            _sk.addGeometry(
                _Part.LineSegment(
                    App.Vector(_p1[0], _p1[1], 0),
                    App.Vector(_p2[0], _p2[1], 0)), False)
        doc.recompute()
        return _sk

    def _block31(doc_name, x0):
        _doc = App.newDocument(doc_name)
        _body = _doc.addObject("PartDesign::Body", "Body")
        _sk = _rect31(_doc, _body, "Sketch", x0, 0, x0 + 20, 10)
        _pad = Guided.create_guided_pad(_doc, _body, _sk, 10.0)
        _psk = _rect31(_doc, _body, "PocketSketch", 2, 2, 4, 4)
        _pocket = Guided.create_guided_pocket(
            _doc, _body, _psk, depth=5.0)
        return _doc, _body, _pad, _pocket

    _doc31g, _body31g, _pad31g, _pocket31g = _block31(
        "r18s31lg", 0)
    _doc31c, _body31c, _pad31c, _pocket31c = _block31(
        "r18s31lc", 0)
    try:
        _pat_g31 = Guided.create_guided_linear_pattern(
            _doc31g, _body31g, _pocket31g,
            (_origin31(_body31g, "X_Axis"), ""),
            mode="Spacing", size=6.0, occurrences=3)
        _pat_c31 = Core.create_guided_linear_pattern(
            _doc31c, _body31c, _pocket31c,
            (_origin31(_body31c, "X_Axis"), ""),
            mode="Extent", size=12.0, occurrences=3)
        check("r18s31_linear_pattern_agree",
              abs(_pad31g.Shape.Volume - 2000.0) < 1e-6
              and abs(_pocket31g.Shape.Volume - 1980.0) < 1e-6
              and _pat_g31.Mode == "Spacing"
              and abs(float(_pat_g31.Offset) - 6.0) < 1e-9
              and int(_pat_g31.Occurrences) == 3
              and bool(_pat_g31.Reversed) is False
              and abs(_pat_g31.Shape.Volume - 1940.0) < 1e-6
              and abs(Guided.pattern_delta_volume(
                  _pat_g31, _pocket31g) + 40.0) < 1e-6
              and _body31g.Tip is _pat_g31
              and _pat_g31.BaseFeature is _pocket31g
              and _pat_c31.Mode == "Extent"
              and abs(float(_pat_c31.Length) - 12.0) < 1e-9
              and abs(_pat_c31.Shape.Volume - 1940.0) < 1e-6
              and abs(Core.pattern_delta_volume(
                  _pat_c31, _pocket31c) + 40.0) < 1e-6
              and _body31c.Tip is _pat_c31)
    finally:
        App.closeDocument(_doc31g.Name)
        App.closeDocument(_doc31c.Name)

    def _disc31(doc_name):
        _doc = App.newDocument(doc_name)
        _body = _doc.addObject("PartDesign::Body", "Body")
        _sk = _doc.addObject("Sketcher::SketchObject", "Sketch")
        _body.addObject(_sk)
        _sk.addGeometry(
            _Part.Circle(App.Vector(0, 0, 0),
                         App.Vector(0, 0, 1), 20), False)
        _doc.recompute()
        _pad = Guided.create_guided_pad(_doc, _body, _sk, 10.0)
        _psk = _rect31(_doc, _body, "PocketSketch",
                       16, -1, 18, 1)
        _pocket = Guided.create_guided_pocket(
            _doc, _body, _psk, depth=5.0)
        return _doc, _body, _pad, _pocket

    _doc31g, _body31g, _pad31g, _pocket31g = _disc31("r18s31pg")
    _doc31c, _body31c, _pad31c, _pocket31c = _disc31("r18s31pc")
    try:
        _pol_g31 = Guided.create_guided_polar_pattern(
            _doc31g, _body31g, _pocket31g,
            (_origin31(_body31g, "Z_Axis"), ""),
            mode="Extent", size=360.0, occurrences=4)
        _pol_c31 = Core.create_guided_polar_pattern(
            _doc31c, _body31c, _pocket31c,
            (_origin31(_body31c, "Z_Axis"), ""),
            mode="Spacing", size=90.0, occurrences=4)
        check("r18s31_polar_pattern_agree",
              abs(_pocket31g.Shape.Volume
                  - 12546.370614) < 1e-4
              and _pol_g31.Mode == "Extent"
              and abs(float(_pol_g31.Angle) - 360.0) < 1e-9
              and int(_pol_g31.Occurrences) == 4
              and abs(_pol_g31.Shape.Volume
                      - 12486.370614) < 1e-4
              and abs(Guided.pattern_delta_volume(
                  _pol_g31, _pocket31g) + 60.0) < 1e-6
              and _body31g.Tip is _pol_g31
              and _pol_c31.Mode == "Spacing"
              and abs(float(_pol_c31.Offset) - 90.0) < 1e-9
              and abs(_pol_c31.Shape.Volume
                      - 12486.370614) < 1e-4
              and abs(Core.pattern_delta_volume(
                  _pol_c31, _pocket31c) + 60.0) < 1e-6
              and _body31c.Tip is _pol_c31)
    finally:
        App.closeDocument(_doc31g.Name)
        App.closeDocument(_doc31c.Name)

    _doc31g, _body31g, _pad31g, _pocket31g = _block31(
        "r18s31mg", -10)
    _doc31c, _body31c, _pad31c, _pocket31c = _block31(
        "r18s31mc", -10)
    try:
        _mir_g31 = Guided.create_guided_mirror(
            _doc31g, _body31g, _pocket31g,
            (_origin31(_body31g, "YZ_Plane"), ""))
        _mir_c31 = Core.create_guided_mirror(
            _doc31c, _body31c, _pocket31c,
            (_origin31(_body31c, "YZ_Plane"), ""))
        check("r18s31_mirror_agree",
              abs(_pocket31g.Shape.Volume - 1980.0) < 1e-6
              and str(_mir_g31.TransformMode) == "Features"
              and abs(_mir_g31.Shape.Volume - 1960.0) < 1e-6
              and abs(Guided.mirror_delta_volume(
                  _mir_g31, _pocket31g) + 20.0) < 1e-6
              and _body31g.Tip is _mir_g31
              and _mir_g31.BaseFeature is _pocket31g
              and str(_mir_c31.TransformMode) == "Features"
              and abs(_mir_c31.Shape.Volume - 1960.0) < 1e-6
              and abs(Core.mirror_delta_volume(
                  _mir_c31, _pocket31c) + 20.0) < 1e-6
              and _body31c.Tip is _mir_c31)
    finally:
        App.closeDocument(_doc31g.Name)
        App.closeDocument(_doc31c.Name)

    class _Bad31(object):
        def isValid(self):
            raise RuntimeError("bad")
        Shape = None

    check("r18s31_junk_agree",
          Guided.pattern_delta_volume(None, object()) is None
          and Core.pattern_delta_volume(object(), None) is None
          and Guided.mirror_delta_volume(None, object()) is None
          and Core.mirror_delta_volume(object(), None) is None
          and Guided.pattern_delta_volume(
              _Bad31(), _Bad31()) is None
          and Core.mirror_delta_volume(
              _Bad31(), _Bad31()) is None)

    # --- R-18 slice 32: guided offset-plane helpers ---
    check("r18s32_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S32:
        check("r18s32_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s32_all_moved_names_identity",
          len(MOVED_S32) == 4
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S32),
          "moved=%d" % len(MOVED_S32))

    _defined_s32 = [n for n in MOVED_S32
                    if callable(getattr(Core, n))]
    check("r18s32_moved_defs_live_in_guidedcore",
          len(_defined_s32) == 3
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s32),
          "defined=%d" % len(_defined_s32))

    guided_defs32 = _top_level_defs(Guided.__file__)
    check("r18s32_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S32 if n in guided_defs32],
          "leaked=%s" % [n for n in MOVED_S32
                         if n in guided_defs32])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree32 = _ast.parse(fh.read(), Core.__file__)
    core_imports32 = []
    for node in _ast.walk(core_tree32):
        if isinstance(node, _ast.Import):
            core_imports32 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports32.append(node.module)
    check("r18s32_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports32
          and "ModernDisplaySketch" not in core_imports32
          and "ModernDisplaySketchCore" not in core_imports32
          and "SketcherGui" not in core_imports32
          and "FreeCADGui" not in core_imports32
          and sorted(set(core_imports32))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports32)))

    ok, detail = _fresh_import_order_s32(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s32_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s32(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s32_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    # The cluster reads only the App global (already in
    # GuidedCore), segment-local names and builtins, so
    # the pin is: every moved function's globals are
    # GuidedCore's namespace, plus MM_PER_IN and the
    # literal defaults.
    check("r18s32_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in _defined_s32)
          and Core.MM_PER_IN == 25.4
          and Core.offset_plane_offset_mm.__defaults__
          == (False,)
          and Core.offset_plane_face_reason.__defaults__ is None
          and Core.create_guided_offset_plane.__defaults__
          == (0.0, False))

    check("r18s32_staying_code_stayed_in_guided",
          Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "edit_snapshot_for_feature"))

    check("r18s32_offset_values_agree",
          Guided.offset_plane_offset_mm(0.0) == 0.0
          and Guided.offset_plane_offset_mm(1.0) == -25.4
          and Core.offset_plane_offset_mm(0.5, True) == 12.7
          and Core.offset_plane_offset_mm(-2.0) == 50.8
          and Guided.offset_plane_offset_mm("0.25") == -6.35
          and Core.offset_plane_offset_mm("junk") == 0.0
          and Guided.offset_plane_offset_mm(None) == 0.0
          and Core.offset_plane_offset_mm(object(), True) == 0.0)

    def _rect32(doc, body, name, x0, y0, x1, y1):
        _sk = doc.addObject("Sketcher::SketchObject", name)
        body.addObject(_sk)
        _pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1),
                (x0, y0)]
        for _p1, _p2 in zip(_pts, _pts[1:]):
            _sk.addGeometry(
                _Part.LineSegment(
                    App.Vector(_p1[0], _p1[1], 0),
                    App.Vector(_p2[0], _p2[1], 0)), False)
        doc.recompute()
        return _sk

    def _top32(obj):
        for _i, _f in enumerate(obj.Shape.Faces):
            if (_f.Surface.TypeId == "Part::GeomPlane"
                    and abs(_f.CenterOfMass.z - 10.0) < 1e-6):
                return "Face%d" % (_i + 1)
        return None

    def _block32(doc_name):
        _doc = App.newDocument(doc_name)
        _body = _doc.addObject("PartDesign::Body", "Body")
        _sk = _rect32(_doc, _body, "Sketch", 0, 0, 20, 10)
        _pad = Guided.create_guided_pad(_doc, _body, _sk, 10.0)
        return _doc, _body, _sk, _pad

    _doc32, _body32, _sk32, _pad32 = _block32("r18s32face")
    try:
        _top = _top32(_pad32)
        _origin32 = [o for o in _body32.Origin.OriginFeatures
                     if getattr(o, "Role", "") == "XY_Plane"][0]
        _body32b = _doc32.addObject("PartDesign::Body", "BodyB")
        _sk32b = _rect32(_doc32, _body32b, "SketchB",
                         30, 0, 40, 10)
        _pad32b = Guided.create_guided_pad(
            _doc32, _body32b, _sk32b, 10.0)
        _disc32 = App.newDocument("r18s32disc")
        try:
            _dbody32 = _disc32.addObject(
                "PartDesign::Body", "Body")
            _dsk32 = _disc32.addObject(
                "Sketcher::SketchObject", "Sketch")
            _dbody32.addObject(_dsk32)
            _dsk32.addGeometry(
                _Part.Circle(App.Vector(0, 0, 0),
                             App.Vector(0, 0, 1), 20), False)
            _disc32.recompute()
            _dpad32 = Guided.create_guided_pad(
                _disc32, _dbody32, _dsk32, 10.0)
            _curved32 = None
            for _i, _f in enumerate(_dpad32.Shape.Faces):
                if _f.Surface.TypeId != "Part::GeomPlane":
                    _curved32 = "Face%d" % (_i + 1)
                    break
            check("r18s32_face_reason_agree",
                  _top == "Face6"
                  and abs(_pad32.Shape.Volume - 2000.0) < 1e-6
                  and Guided.offset_plane_face_reason(
                      _body32, _pad32, _top) is None
                  and Core.offset_plane_face_reason(
                      _body32, _pad32, _top) is None
                  and Guided.offset_plane_face_reason(
                      _body32, _sk32, "Face1")
                  == "Pick a model face \u2014 not a sketch."
                  and Core.offset_plane_face_reason(
                      _body32, _pad32, "Edge1")
                  == ("Click on a flat face \u2014 not an edge, "
                      "a vertex, or the whole object.")
                  and Guided.offset_plane_face_reason(
                      _body32, _pad32, "Face999")
                  == "That face does not exist on Pad."
                  and Core.offset_plane_face_reason(
                      _body32, _origin32, "Face1")
                  == ("Pick a model face on the solid \u2014 not "
                      "an origin plane or axis.")
                  and Guided.offset_plane_face_reason(
                      _dbody32, _dpad32, _curved32)
                  == "That face is not flat \u2014 pick a planar face."
                  and Core.offset_plane_face_reason(
                      _body32, _pad32b, _top32(_pad32b))
                  == ("That face belongs to another Body \u2014 "
                      "pick a face in Body."))
        finally:
            App.closeDocument(_disc32.Name)
    finally:
        App.closeDocument(_doc32.Name)

    _doc32g, _body32g, _sk32g, _pad32g = _block32("r18s32pg")
    _doc32c, _body32c, _sk32c, _pad32c = _block32("r18s32pc")
    try:
        _plane_g32 = Guided.create_guided_offset_plane(
            _doc32g, _body32g, (_pad32g, _top32(_pad32g)),
            distance_in=0.5, flip=False)
        _plane_c32 = Core.create_guided_offset_plane(
            _doc32c, _body32c, (_pad32c, [_top32(_pad32c)]),
            distance_in=0.25, flip=True)
        _plane_d32 = Core.create_guided_offset_plane(
            _doc32c, _body32c, (_pad32c, _top32(_pad32c)))
        check("r18s32_create_plane_agree",
              _plane_g32.TypeId == "PartDesign::Plane"
              and str(_plane_g32.MapMode) == "FlatFace"
              and [(o.Name, list(s)) for o, s
                   in _plane_g32.AttachmentSupport]
              == [("Pad", ["Face6"])]
              and abs(float(_plane_g32.AttachmentOffset.Base.z)
                      + 12.7) < 1e-9
              and abs(float(_plane_g32.Placement.Base.z)
                      + 2.7) < 1e-6
              and _body32g.Tip is _pad32g
              and Guided.offset_plane_face_reason(
                  _body32g, _plane_g32, "Face1")
              == "Pick a model face \u2014 not a datum plane."
              and _plane_c32.TypeId == "PartDesign::Plane"
              and str(_plane_c32.MapMode) == "FlatFace"
              and abs(float(_plane_c32.AttachmentOffset.Base.z)
                      - 6.35) < 1e-9
              and abs(float(_plane_c32.Placement.Base.z)
                      - 16.35) < 1e-6
              and abs(float(_plane_d32.AttachmentOffset.Base.z))
              < 1e-9
              and abs(float(_plane_d32.Placement.Base.z)
                      - 10.0) < 1e-6
              and _body32c.Tip is _pad32c)
    finally:
        App.closeDocument(_doc32g.Name)
        App.closeDocument(_doc32c.Name)

    _doc32j, _body32, _sk32j, _pad32 = _block32("r18s32junk")
    try:
        _junk32 = (
          Guided.offset_plane_face_reason(None, None, "Face1")
          == "Select a planar face in the canvas."
          and Core.offset_plane_face_reason(
              _body32, _pad32, 3)
          == ("Click on a flat face \u2014 not an edge, "
              "a vertex, or the whole object.")
          and Guided.offset_plane_face_reason(
              _body32, _pad32, "FaceX")
          == ("Click on a flat face \u2014 not an edge, "
              "a vertex, or the whole object.")
          and Core.offset_plane_face_reason(
              _body32, _pad32, "")
          == ("Click on a flat face \u2014 not an edge, "
              "a vertex, or the whole object."))
    finally:
        App.closeDocument(_doc32j.Name)
    check("r18s32_junk_agree", _junk32)

    # --- R-18 slice 33: guided split cluster ---
    # Import-home decision (deliberate): App / Part /
    # Sketcher already in GuidedCore (Sketcher guarded),
    # lazy inner BOPTools moved verbatim and pinned in
    # the exact-import list below; no Guided / Sketch /
    # SketchCore import, no cycle either order.
    check("r18s33_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S33:
        check("r18s33_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s33_all_moved_names_identity",
          len(MOVED_S33) == 14
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S33),
          "moved=%d" % len(MOVED_S33))

    _defined_s33 = [n for n in MOVED_S33
                    if callable(getattr(Core, n))]
    check("r18s33_moved_defs_live_in_guidedcore",
          len(_defined_s33) == 13
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s33),
          "defined=%d" % len(_defined_s33))

    guided_defs33 = _top_level_defs(Guided.__file__)
    check("r18s33_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S33 if n in guided_defs33],
          "leaked=%s" % [n for n in MOVED_S33
                         if n in guided_defs33])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree33 = _ast.parse(fh.read(), Core.__file__)
    core_imports33 = []
    for node in _ast.walk(core_tree33):
        if isinstance(node, _ast.Import):
            core_imports33 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports33.append(node.module)
    check("r18s33_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports33
          and "ModernDisplaySketch" not in core_imports33
          and "ModernDisplaySketchCore" not in core_imports33
          and "SketcherGui" not in core_imports33
          and "FreeCADGui" not in core_imports33
          and sorted(set(core_imports33))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports33)))

    ok, detail = _fresh_import_order_s33(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s33_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s33(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s33_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    # The cluster reads only the App / Part / Sketcher
    # globals (already in GuidedCore), segment-local
    # names and builtins, so the pin is: every moved
    # function's globals are GuidedCore's namespace,
    # plus SPLIT_PROFILE_MARGIN and the defaults
    # (create_split_profile's margin default binds the
    # segment-local constant, value 5.0).
    check("r18s33_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in _defined_s33)
          and Core.SPLIT_PROFILE_MARGIN == 5.0
          and Core.create_split_profile.__defaults__
          == (5.0,)
          and Core.create_guided_split.__defaults__
          == ("Split Body",)
          and all(getattr(Core, n).__defaults__ is None
                  for n in _defined_s33
                  if n not in ("create_split_profile",
                               "create_guided_split")))

    check("r18s33_staying_code_stayed_in_guided",
          Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "edit_snapshot_for_feature"))

    def _vec33(v):
        return tuple(round(float(c), 6)
                     for c in (v.x, v.y, v.z))

    _frame33 = Core._plane_frame(App.Vector(0, 0, 0),
                                 App.Vector(1, 0, 0))
    check("r18s33_labels_and_reasons_agree",
          Guided.split_tool_label(None) == "\u2014"
          and Core.split_tool_label(("plane", object()))
          == "?"
          and Guided.split_misses_reason()
          == ("The plane misses the body \u2014 nothing "
              "would be removed.")
          and Core.split_extend_reason(None).startswith(
              "Extend is a no-op for a datum plane")
          and Guided.split_extend_reason(
              ("plane", None)).startswith(
              "Extend is a no-op for this datum plane")
          and Core.split_extend_reason(
              ("face", None)).startswith(
              "Extend is available for this face")
          and Guided._same_obj(None, None) is False
          and Core._same_obj(object(), object()) is False
          and _vec33(_frame33[1]) == (0.0, 0.0, -1.0)
          and _vec33(_frame33[2]) == (0.0, 1.0, 0.0)
          and _vec33(_frame33[3]) == (1.0, 0.0, 0.0))

    def _rect33(doc, body, name, x0, y0, x1, y1):
        _sk = doc.addObject("Sketcher::SketchObject", name)
        body.addObject(_sk)
        _pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1),
                (x0, y0)]
        for _p1, _p2 in zip(_pts, _pts[1:]):
            _sk.addGeometry(
                _Part.LineSegment(
                    App.Vector(_p1[0], _p1[1], 0),
                    App.Vector(_p2[0], _p2[1], 0)), False)
        doc.recompute()
        return _sk

    def _face33(obj, axis, value):
        for _i, _f in enumerate(obj.Shape.Faces):
            if _f.Surface.TypeId != "Part::GeomPlane":
                continue
            _c = _f.CenterOfMass
            _got = {"x": _c.x, "y": _c.y, "z": _c.z}[axis]
            if abs(_got - value) < 1e-6:
                return "Face%d" % (_i + 1)
        return None

    def _block33(doc_name):
        _doc = App.newDocument(doc_name)
        _body = _doc.addObject("PartDesign::Body", "Body")
        _sk = _rect33(_doc, _body, "Sketch", 0, 0, 20, 10)
        _pad = Guided.create_guided_pad(_doc, _body, _sk, 10.0)
        return _doc, _body, _sk, _pad

    _doc33, _body33, _sk33, _pad33 = _block33("r18s33reason")
    try:
        _top33 = _face33(_pad33, "z", 10.0)
        _plane33 = Guided.create_guided_offset_plane(
            _doc33, _body33, (_pad33, _top33),
            distance_in=5.0 / 25.4, flip=False)
        _body33b = _doc33.addObject("PartDesign::Body", "BodyB")
        _sk33b = _rect33(_doc33, _body33b, "SketchB",
                         30, 0, 40, 10)
        _pad33b = Guided.create_guided_pad(
            _doc33, _body33b, _sk33b, 10.0)
        _origin33 = [o for o in _body33.Origin.OriginFeatures
                     if getattr(o, "Role", "")
                     == "XY_Plane"][0]
        check("r18s33_tool_reason_agree",
              _top33 == "Face6"
              and abs(_pad33.Shape.Volume - 2000.0) < 1e-6
              and Guided.split_tool_reason(
                  _body33, _pad33, _top33) is None
              and Core.split_tool_reason(
                  _body33, _plane33, "Face1") is None
              and Guided.split_tool_reason(
                  _body33, None, _top33)
              == "Select a splitting tool in the canvas."
              and Core.split_tool_reason(
                  _body33, _sk33, "Face1")
              == ("Pick a datum plane or a planar face "
                  "\u2014 not a sketch.")
              and Guided.split_tool_reason(
                  _body33, _pad33, "Edge1")
              == ("Click a datum plane or a flat face "
                  "\u2014 not an edge, a vertex, or the "
                  "whole object.")
              and Core.split_tool_reason(
                  _body33, _pad33, "Face999")
              == "That face does not exist on Pad."
              and Guided.split_tool_reason(
                  _body33, _origin33, "Face1")
              == ("Pick a datum plane or a planar face "
                  "\u2014 not an origin plane or axis.")
              and Core.split_tool_reason(
                  _body33, _pad33b,
                  _face33(_pad33b, "z", 10.0))
              == ("That face belongs to another Body "
                  "\u2014 pick a face in Body.")
              and Guided.split_tool_reason(
                  _body33b, _plane33, "Face1")
              == ("That plane belongs to another Body "
                  "\u2014 pick a datum plane in BodyB.")
              and Guided.split_tool_label(
                  ("face", (_pad33, _top33))) == "Pad Face6"
              and Core.split_tool_label(
                  ("plane", _plane33)) == "Plane"
              and Guided._same_obj(
                  _pad33, _doc33.getObject(_pad33.Name))
              is True
              and Core._same_obj(_pad33, _sk33) is False)
        _pt33, _nrm33 = Core.split_tool_plane(
            ("plane", _plane33))
        _shape33 = Guided.split_tool_shape(
            ("plane", _plane33), _pad33.Shape)
        _keep33, _off33 = Core.split_preview_pieces(
            _pad33.Shape, ("plane", _plane33))
        check("r18s33_preview_volumes_agree",
              _vec33(_pt33) == (0.0, 0.0, 5.0)
              and _vec33(_nrm33) == (0.0, 0.0, 1.0)
              and abs(_shape33.Area - 900.0) < 1e-6
              and _vec33(_shape33.CenterOfMass)
              == (10.0, 5.0, 5.0)
              and abs(_keep33.Volume - 1000.0) < 1e-6
              and abs(_off33.Volume - 1000.0) < 1e-6
              and abs(_keep33.BoundBox.ZMax - 5.0) < 1e-6
              and abs(_off33.BoundBox.ZMin - 5.0) < 1e-6
              and abs(Guided.split_preview_volumes(
                  _pad33.Shape, ("plane", _plane33))[0]
                  - 1000.0) < 1e-6
              and abs(Guided.split_preview_volumes(
                  _pad33.Shape, ("plane", _plane33))[1]
                  - 1000.0) < 1e-6
              and Core.split_preview_volumes(
                  _pad33.Shape, ("face", (_pad33, _top33)))
              == (None, None)
              and Guided.split_preview_volumes(
                  None, ("plane", _plane33)) == (None, None)
              and Core.split_preview_pieces(
                  None, ("plane", _plane33)) == (None, None))
    finally:
        App.closeDocument(_doc33.Name)

    _doc33g, _body33g, _sk33g, _pad33g = _block33("r18s33sg")
    _doc33c, _body33c, _sk33c, _pad33c = _block33("r18s33sc")
    try:
        _plane33g = Guided.create_guided_offset_plane(
            _doc33g, _body33g,
            (_pad33g, _face33(_pad33g, "z", 10.0)),
            distance_in=5.0 / 25.4, flip=False)
        _poc33g, _prof33g = Guided.create_guided_split(
            _doc33g, _body33g, ("plane", _plane33g))
        _plane33c = Core.create_guided_offset_plane(
            _doc33c, _body33c,
            (_pad33c, _face33(_pad33c, "z", 10.0)),
            distance_in=5.0 / 25.4, flip=False)
        _poc33c, _prof33c = Core.create_guided_split(
            _doc33c, _body33c, ("plane", _plane33c))
        check("r18s33_create_split_agree",
              _poc33g.TypeId == "PartDesign::Pocket"
              and _poc33g.Label == "Split Body"
              and str(_poc33g.Type) == "UpToFace"
              and _poc33g.UpToFace[0].Name == "Plane"
              and list(_poc33g.UpToFace[1]) == ["Face1"]
              and _prof33g.Name == "SketchSplit"
              and abs(_poc33g.Shape.Volume - 1000.0) < 1e-6
              and abs(_poc33g.Shape.BoundBox.ZMax - 5.0)
              < 1e-6
              and _body33g.Tip.Name == "SplitPocket"
              and _poc33c.TypeId == "PartDesign::Pocket"
              and _poc33c.Label == "Split Body"
              and abs(_poc33c.Shape.Volume - 1000.0) < 1e-6
              and abs(_poc33c.Shape.BoundBox.ZMax - 5.0)
              < 1e-6
              and _body33c.Tip.Name == "SplitPocket"
              and len(_prof33c.Geometry) == 4
              and len(_prof33c.Constraints) == 4)
    finally:
        App.closeDocument(_doc33g.Name)
        App.closeDocument(_doc33c.Name)

    _doc33j, _body33j, _sk33j, _pad33j = _block33("r18s33junk")
    try:
        _plane33j = Guided.create_guided_offset_plane(
            _doc33j, _body33j,
            (_pad33j, _face33(_pad33j, "z", 10.0)),
            distance_in=0.5, flip=True)
        _junk33 = (
          Guided.split_tool_reason(_body33j, _pad33j, 3)
          == ("Click a datum plane or a flat face "
              "\u2014 not an edge, a vertex, or the "
              "whole object.")
          and Core.split_tool_reason(
              _body33j, _pad33j, "FaceX")
          == ("Click a datum plane or a flat face "
              "\u2014 not an edge, a vertex, or the "
              "whole object.")
          and Guided.split_preview_volumes(
              _pad33j.Shape, ("plane", _plane33j))
          == (None, None))
        try:
            Core.create_guided_split(
                _doc33j, _body33j, ("plane", _plane33j))
            _junk33 = False
        except ValueError as _exc33:
            _junk33 = _junk33 and str(_exc33) == (
                "The plane misses the body \u2014 "
                "nothing would be removed.")
        _empty33 = _doc33j.addObject(
            "PartDesign::Body", "BodyEmpty")
        try:
            Guided.create_guided_split(
                _doc33j, _empty33, ("plane", _plane33j))
            _junk33 = False
        except ValueError as _exc33:
            _junk33 = _junk33 and str(_exc33) == (
                "The target Body has no solid to split.")
    finally:
        App.closeDocument(_doc33j.Name)
    check("r18s33_junk_agree", _junk33)

    # --- R-18 slice 34: hole thread table ---
    # Import-home decision (deliberate): segment-local
    # names and builtins only, no new import, exact-
    # import set unchanged; no Guided / Sketch /
    # SketchCore import, no cycle either order.  The
    # tables are mutable but never rebound or mutated
    # (writer audit), so identity below is exact.
    check("r18s34_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S34:
        check("r18s34_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s34_all_moved_names_identity",
          len(MOVED_S34) == 4
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S34),
          "moved=%d" % len(MOVED_S34))

    _defined_s34 = [n for n in MOVED_S34
                    if callable(getattr(Core, n))]
    check("r18s34_moved_defs_live_in_guidedcore",
          len(_defined_s34) == 2
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _defined_s34),
          "defined=%d" % len(_defined_s34))

    guided_defs34 = _top_level_defs(Guided.__file__)
    check("r18s34_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S34 if n in guided_defs34],
          "leaked=%s" % [n for n in MOVED_S34
                         if n in guided_defs34])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree34 = _ast.parse(fh.read(), Core.__file__)
    core_imports34 = []
    for node in _ast.walk(core_tree34):
        if isinstance(node, _ast.Import):
            core_imports34 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports34.append(node.module)
    check("r18s34_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports34
          and "ModernDisplaySketch" not in core_imports34
          and "ModernDisplaySketchCore" not in core_imports34
          and "SketcherGui" not in core_imports34
          and "FreeCADGui" not in core_imports34
          and sorted(set(core_imports34))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports34)))

    ok, detail = _fresh_import_order_s34(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s34_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s34(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore in through
    # the shim; only identity + clean exit are required here.
    check("r18s34_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    # The cluster reads only segment-local names and
    # builtins, so the pin is: both moved functions'
    # globals are GuidedCore's namespace, plus the
    # defaults (threadclass "", modeled False).
    check("r18s34_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in _defined_s34)
          and Core.hole_thread_cut_diameter.__defaults__
          == ("", False)
          and Core._hole_thread_class_clearance.__defaults__
          is None)

    check("r18s34_staying_code_stayed_in_guided",
          Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "guided_edit_fallback_reason"))

    check("r18s34_table_shape",
          sorted(Core._HOLE_THREAD_TABLE)
          == ["BSF", "BSP", "BSW", "ISOMetricFineProfile",
              "ISOMetricProfile", "ISOTyre", "NPT", "UNC",
              "UNEF", "UNF"]
          and {k: len(Core._HOLE_THREAD_TABLE[k])
               for k in Core._HOLE_THREAD_TABLE}
          == {"BSF": 30, "BSP": 24, "BSW": 30,
              "ISOMetricFineProfile": 172,
              "ISOMetricProfile": 40, "ISOTyre": 19,
              "NPT": 19, "UNC": 33, "UNEF": 24, "UNF": 25}
          and sum(len(v) for v in
                  Core._HOLE_THREAD_TABLE.values()) == 416
          and len(Core._HOLE_THREAD_CLASS_G) == 25
          and Core._HOLE_THREAD_CLASS_G[0] == (0.2, 0.017)
          and Core._HOLE_THREAD_CLASS_G[-1] == (8.0, 0.1))

    # Exhaustive pin: every designation's raw row plus
    # plain / modeled-6G / modeled-6H / modeled-2B cut
    # diameters, hashed (value first pinned pre-move
    # through the Guided path, slice-34 probe).
    import hashlib as _hashlib34
    _rows34 = []
    for _fam34 in sorted(Core._HOLE_THREAD_TABLE):
        for _size34 in sorted(Core._HOLE_THREAD_TABLE[_fam34]):
            _rows34.append(
                (_fam34, _size34,
                 Core._HOLE_THREAD_TABLE[_fam34][_size34],
                 Core.hole_thread_cut_diameter(_fam34, _size34),
                 Core.hole_thread_cut_diameter(
                     _fam34, _size34, "6G", True),
                 Core.hole_thread_cut_diameter(
                     _fam34, _size34, "6H", True),
                 Core.hole_thread_cut_diameter(
                     _fam34, _size34, "2B", True)))
    check("r18s34_exhaustive_table_agree",
          len(_rows34) == 416
          and _hashlib34.sha256(
              repr(_rows34).encode()).hexdigest()
          == "a75122add236d48ac882c6ed0a94125ea8667217"
             "05511395c3b45ddaecd71ce3")

    def _close34(a, b):
        return a is not None and abs(a - b) < 1e-9

    check("r18s34_cut_diameters_agree",
          _close34(Guided.hole_thread_cut_diameter(
              "ISOMetricProfile", "M6x1.0"), 5.0)
          and _close34(Core.hole_thread_cut_diameter(
              "ISOMetricProfile", "M6x1.0", "6G", True), 5.026)
          and _close34(Guided.hole_thread_cut_diameter(
              "ISOMetricProfile", "M6x1.0", "6H", True), 5.0)
          and _close34(Core.hole_thread_cut_diameter(
              "ISOMetricProfile", "M10x1.5"), 8.5)
          and _close34(Guided.hole_thread_cut_diameter(
              "ISOMetricFineProfile", "M6x0.75"), 5.25)
          and _close34(Core.hole_thread_cut_diameter(
              "UNC", "1/4"), 5.1)
          and _close34(Guided.hole_thread_cut_diameter(
              "UNF", "1/4"), 5.5)
          and _close34(Core.hole_thread_cut_diameter(
              "UNEF", "1/4"), 5.7)
          and _close34(Guided.hole_thread_cut_diameter(
              "BSW", "1/4"), 5.1)
          and _close34(Core.hole_thread_cut_diameter(
              "BSF", "1/4"), 5.3)
          and _close34(Guided.hole_thread_cut_diameter(
              "BSP", "1/8"), 8.8))

    check("r18s34_family_formulas_agree",
          _close34(Guided.hole_thread_cut_diameter(
              "NPT", "1/4"), 12.0228)
          and _close34(Core.hole_thread_cut_diameter(
              "NPT", "1/4", "6G", True), 12.0548)
          and _close34(Guided.hole_thread_cut_diameter(
              "BSP", "1 1/8"), 35.679227435499996)
          and _close34(Core.hole_thread_cut_diameter(
              "BSP", "1 1/8", "6G", True), 35.7212274355)
          and _close34(Guided.hole_thread_cut_diameter(
              "ISOTyre", "8v1"), 7.004)
          and _close34(Core.hole_thread_cut_diameter(
              "ISOTyre", "8v1", "6G", True), 7.028))

    check("r18s34_clearance_bands_agree",
          Guided._hole_thread_class_clearance("6G", 0.1)
          == 0.017
          and Core._hole_thread_class_clearance("6G", 0.2)
          == 0.017
          and Guided._hole_thread_class_clearance("6G", 0.21)
          == 0.018
          and Core._hole_thread_class_clearance("6G", 1.0)
          == 0.026
          and Guided._hole_thread_class_clearance("6G", 1.01)
          == 0.028
          and Core._hole_thread_class_clearance("6G", 8.0)
          == 0.1
          and Guided._hole_thread_class_clearance("6G", 8.01)
          == 0.0
          and Core._hole_thread_class_clearance("6H", 1.0)
          == 0.0
          and Guided._hole_thread_class_clearance("2B", 1.27)
          == 0.0)

    check("r18s34_junk_agree",
          Guided.hole_thread_cut_diameter(None, "M6x1.0")
          is None
          and Core.hole_thread_cut_diameter("", "M6x1.0")
          is None
          and Guided.hole_thread_cut_diameter(
              "None", "M6x1.0") is None
          and Core.hole_thread_cut_diameter(
              "ISOMetricProfile", "") is None
          and Guided.hole_thread_cut_diameter(
              "ISOMetricProfile", None) is None
          and Core.hole_thread_cut_diameter("UNC", "1/4-20")
          is None
          and Guided.hole_thread_cut_diameter(
              "Nope", "M6x1.0") is None
          and Core.hole_thread_cut_diameter(
              "ISOMetricProfile", "M6") is None
          and Guided._hole_thread_class_clearance("", 1.0)
          == 0.0
          and Core._hole_thread_class_clearance("G", 1.0)
          == 0.0
          and Guided._hole_thread_class_clearance(None, 1.0)
          == 0.0
          and Core._hole_thread_class_clearance(6, 1.0)
          == 0.0
          and Guided._hole_thread_class_clearance("6g", 1.0)
          == 0.0)

    # --- R-18 slice 35: guided Hole core helpers ---
    # Import-home decision (deliberate): App / Part
    # globals already in GuidedCore, resident helpers
    # _base_shape / hole_thread_cut_diameter, lazy
    # inner math imports moved verbatim (exact-import
    # list gains math); no new top-level import, no
    # Guided / Sketch / SketchCore import, no cycle
    # either order.  Functions only, no rebound state.
    check("r18s35_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S35:
        check("r18s35_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s35_all_moved_names_identity",
          len(MOVED_S35) == 9
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S35),
          "moved=%d" % len(MOVED_S35))

    check("r18s35_moved_defs_live_in_guidedcore",
          all(getattr(Core, n).__module__
              == "ModernDisplayGuidedCore"
              for n in MOVED_S35))

    guided_defs35 = _top_level_defs(Guided.__file__)
    check("r18s35_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S35 if n in guided_defs35],
          "leaked=%s" % [n for n in MOVED_S35
                         if n in guided_defs35])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree35 = _ast.parse(fh.read(), Core.__file__)
    core_imports35 = []
    for node in _ast.walk(core_tree35):
        if isinstance(node, _ast.Import):
            core_imports35 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports35.append(node.module)
    check("r18s35_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports35
          and "ModernDisplaySketch" not in core_imports35
          and "ModernDisplaySketchCore" not in core_imports35
          and "SketcherGui" not in core_imports35
          and "FreeCADGui" not in core_imports35
          and sorted(set(core_imports35))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports35)))

    ok, detail = _fresh_import_order_s35(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s35_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s35(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    check("r18s35_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s35_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in MOVED_S35)
          and Core.hole_points.__globals__["Part"] is Core.Part
          and Core._hole_span.__globals__["App"] is Core.App
          and Core.hole_centre_volumes.__globals__[
              "_base_shape"] is Core._base_shape
          and Core.hole_removed_volume.__globals__[
              "hole_thread_cut_diameter"]
          is Core.hole_thread_cut_diameter
          and Core.hole_points.__defaults__ is None
          and Core._hole_span.__defaults__ is None
          and Core._hole_cylinder.__defaults__ is None
          and Core._hole_cut_tool.__defaults__
          == ("None", 0.0, 0.0, 90.0)
          and Core._hole_drill_cone.__defaults__
          == ("Flat", 118.0)
          and Core.hole_tool_shape.__defaults__
          == ("Dimension", False, None, "None", 0.0, 0.0,
              90.0, "Flat", 118.0)
          and Core.hole_centre_volumes.__defaults__
          == ("Dimension", False, None, "None", 0.0, 0.0,
              90.0, "Flat", 118.0, False, "None", "", "",
              False)
          and Core.hole_removed_volume.__defaults__
          == Core.hole_centre_volumes.__defaults__
          and Core.create_guided_hole.__defaults__
          == (5.0, 5.0, False, "None", 0.0, 0.0, 90.0,
              False, "None", "", "", "Medium", False,
              "Hole Depth", 0.0, "Right", "Flat", 118.0))

    check("r18s35_staying_code_stayed_in_guided",
          Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "create_sketch"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-35 probe: 20x20x10 block, centres
    # (5, 5) / (15, 15), construction point ignored).
    def _close35(a, b):
        return a is not None and abs(a - b) < 1e-4

    _doc35 = App.newDocument("R18S35Gate")
    try:
        _body35 = _doc35.addObject("PartDesign::Body", "Body")
        _sk35 = _doc35.addObject(
            "Sketcher::SketchObject", "SkBase")
        _body35.addObject(_sk35)
        for _a35, _b35 in [((0, 0), (20, 0)),
                           ((20, 0), (20, 20)),
                           ((20, 20), (0, 20)),
                           ((0, 20), (0, 0))]:
            _sk35.addGeometry(
                _Part.LineSegment(
                    App.Vector(_a35[0], _a35[1], 0),
                    App.Vector(_b35[0], _b35[1], 0)), False)
        _base35 = _doc35.addObject("PartDesign::Pad", "Base")
        _body35.addObject(_base35)
        _base35.Profile = _sk35
        _base35.Length = 10.0
        _doc35.recompute()
        _top35 = None
        for _i35, _f35 in enumerate(_body35.Shape.Faces):
            if (abs(_f35.CenterOfMass.z - 10) < 1e-6
                    and abs(_f35.Surface.Axis.z) > 0.999):
                _top35 = "Face%d" % (_i35 + 1)
        _hsk35 = _doc35.addObject(
            "Sketcher::SketchObject", "HoleSketch")
        _body35.addObject(_hsk35)
        _hsk35.AttachmentSupport = [(_base35, _top35)]
        _hsk35.MapMode = "FlatFace"
        _hsk35.addGeometry(
            _Part.Point(App.Vector(5, 5, 0)), False)
        _hsk35.addGeometry(
            _Part.Point(App.Vector(15, 15, 0)), False)
        _hsk35.addGeometry(
            _Part.Point(App.Vector(1, 1, 0)), True)
        _hsk35.addGeometry(
            _Part.LineSegment(App.Vector(0, 0, 0),
                              App.Vector(1, 1, 0)), False)
        _doc35.recompute()

        check("r18s35_points_and_junk_agree",
              Guided.hole_points(_hsk35)
              == [(5.0, 5.0), (15.0, 15.0)]
              and Core.hole_points(_hsk35)
              == [(5.0, 5.0), (15.0, 15.0)]
              and Guided.hole_points(None) == []
              and Core.hole_points(object()) == [])

        _span35 = Core._hole_span(
            _hsk35, 5.0, "Dimension", False, _body35.Shape)
        _span35t = Guided._hole_span(
            _hsk35, 5.0, "ThroughAll", False, _body35.Shape)
        check("r18s35_span_agree",
              _close35(_span35[0], 5.0)
              and tuple(_span35[1]) == (-0.0, -0.0, -1.0)
              and tuple(_span35[2]) == (0.0, 0.0, 1.0)
              and _close35(_span35t[0], 11.0)
              and Core._hole_span(_hsk35, 5.0, "Nope", False,
                                  _body35.Shape) is None
              and Guided._hole_span(_hsk35, 0.0, "Dimension",
                                    False,
                                    _body35.Shape) is None)

        _tool35 = Guided.hole_tool_shape(_hsk35, 6.0, 5.0)
        _tool35b = Core.hole_tool_shape(
            _hsk35, 6.0, 5.0, cuttype="Counterbore",
            cutdiameter=11.0, cutdepth=2.0)
        _tool35c = Guided.hole_tool_shape(
            _hsk35, 6.0, 5.0, drillpoint="Angled",
            drillangle=118.0)
        check("r18s35_tool_volumes_agree",
              _close35(_tool35.Volume, 282.743339)
              and _tool35.isValid()
              and len(_tool35.Solids) == 2
              and _close35(_tool35b.Volume, 549.778714)
              and _close35(_tool35c.Volume, 316.721206)
              and Core.hole_tool_shape(_hsk35, 0.0, 5.0)
              is None
              and Guided.hole_tool_shape(None, 6.0, 5.0)
              is None)

        _centres35 = Core.hole_centre_volumes(
            _body35, _hsk35, 6.0, 5.0)
        check("r18s35_removed_centres_agree",
              _close35(Guided.hole_removed_volume(
                  _body35, _hsk35, 6.0, 5.0), 282.743339)
              and _close35(Core.hole_removed_volume(
                  _body35, _hsk35, 6.0, 5.0,
                  cuttype="Countersink", cutdiameter=11.0,
                  cutangle=90.0), 432.056011)
              and _close35(Guided.hole_removed_volume(
                  _body35, _hsk35, 6.0, 5.0,
                  type_="ThroughAll"), 565.486678)
              and len(_centres35) == 2
              and _close35(_centres35[0][2], 141.371669)
              and _close35(_centres35[1][2], 141.371669)
              and Core.hole_removed_volume(
                  _body35, _hsk35, 0.0, 5.0) is None
              and Guided.hole_centre_volumes(
                  None, _hsk35, 6.0, 5.0) is None)

        check("r18s35_threaded_removed_agree",
              _close35(Guided.hole_removed_volume(
                  _body35, _hsk35, 6.0, 10.0, threaded=True,
                  threadtype="ISOMetricProfile",
                  threadsize="M6x1.0"), 392.699082)
              and _close35(Core.hole_removed_volume(
                  _body35, _hsk35, 6.0, 10.0, threaded=True,
                  threadtype="ISOMetricProfile",
                  threadsize="M6x1.0", threadclass="6G",
                  modeled=True), 396.793771))

        _hole35 = Guided.create_guided_hole(
            _doc35, _body35, _hsk35, diameter=3.0,
            depth=10.0, cuttype="Counterbore",
            cutdiameter=7.0, cutdepth=2.0)
        _vol35 = _body35.Shape.Volume
        _hole35b = Core.create_guided_hole(
            _doc35, _body35, _hsk35, diameter=6.0,
            depth=5.0, threaded=True,
            threadtype="ISOMetricProfile",
            threadsize="M6x1.0", threadclass="6H",
            modeled=True, drillpoint="Angled",
            drillangle=118.0)
        check("r18s35_created_hole_agree",
              _hole35.TypeId == "PartDesign::Hole"
              and _close35(float(_hole35.Diameter), 3.0)
              and _close35(float(_hole35.Depth), 10.0)
              and str(_hole35.DrillPoint) == "Flat"
              and not _hole35.Reversed
              and _hole35.isValid()
              and _close35(_vol35, 3732.964624)
              and bool(_hole35b.Threaded)
              and str(_hole35b.ThreadType)
              == "ISOMetricProfile"
              and str(_hole35b.ThreadSize) == "M6x1.0"
              and str(_hole35b.ThreadClass) == "6H"
              and bool(_hole35b.ModelThread)
              and str(_hole35b.DrillPoint) == "Angled"
              and _hole35b.isValid()
              and _close35(_body35.Shape.Volume,
                           3632.278287))
    finally:
        try:
            App.closeDocument(_doc35.Name)
        except Exception:
            pass

    # --- R-18 slice 36: hole presets + multi pair ---
    # Import-home decision (deliberate): App global
    # already in GuidedCore, segment-local names,
    # lazy inner json imports moved verbatim (exact-
    # import list gains json); no new top-level
    # import, no Guided / Sketch / SketchCore import,
    # no cycle either order.  Builtins table mutable
    # but never rebound/mutated (writer audit).
    check("r18s36_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S36:
        check("r18s36_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s36_all_moved_names_identity",
          len(MOVED_S36) == 13
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S36),
          "moved=%d" % len(MOVED_S36))

    _funcs36 = [n for n in MOVED_S36
                if callable(getattr(Core, n))]
    check("r18s36_moved_defs_live_in_guidedcore",
          len(_funcs36) == 8
          and all(getattr(Core, n).__module__
                  == "ModernDisplayGuidedCore"
                  for n in _funcs36))

    guided_defs36 = _top_level_defs(Guided.__file__)
    check("r18s36_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S36 if n in guided_defs36],
          "leaked=%s" % [n for n in MOVED_S36
                         if n in guided_defs36])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree36 = _ast.parse(fh.read(), Core.__file__)
    core_imports36 = []
    for node in _ast.walk(core_tree36):
        if isinstance(node, _ast.Import):
            core_imports36 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports36.append(node.module)
    check("r18s36_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports36
          and "ModernDisplaySketch" not in core_imports36
          and "ModernDisplaySketchCore" not in core_imports36
          and "SketcherGui" not in core_imports36
          and "FreeCADGui" not in core_imports36
          and sorted(set(core_imports36))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports36)))

    ok, detail = _fresh_import_order_s36(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s36_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s36(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    check("r18s36_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s36_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in _funcs36)
          and Core._hole_preset_param_group.__globals__[
              "App"] is Core.App
          and Core.hole_preset_get.__globals__[
              "hole_presets_load"] is Core.hole_presets_load
          and Core.hole_presets_load.__globals__[
              "_HOLE_PRESET_BUILTINS"]
          is Core._HOLE_PRESET_BUILTINS
          and all(getattr(Core, n).__defaults__ is None
                  for n in _funcs36)
          and Core._HOLE_PRESET_PARAM_PATH
          == "User parameter:BaseApp/Preferences/Mod/ModernDisplay"
          and Core._HOLE_PRESET_PARAM_KEY == "HolePresetsJson"
          and Core._HOLE_PRESET_SHOW_KEY == "ShowHolePresets"
          and Core._MULTI_THICKNESS_SHOW_KEY == "MultiThickness")

    check("r18s36_staying_code_stayed_in_guided",
          Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "edit_snapshot_for_feature"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-36 probe, fresh HOME).  Parameter state
    # is captured and restored exactly.
    _group36 = Core._hole_preset_param_group()
    _raw36 = (_group36.GetString(
        Core._HOLE_PRESET_PARAM_KEY, "")
        if _group36 is not None else "")
    _shown36 = Guided.hole_presets_shown()
    _multi36 = Guided.multi_thickness_shown()
    try:
        check("r18s36_presets_load_and_get_agree",
              sorted(Core._HOLE_PRESET_BUILTINS.keys())
              == ["1/4-20 tapped",
                  "M6 clearance / counterbore"]
              and Core._HOLE_PRESET_BUILTINS[
                  "M6 clearance / counterbore"]["diameter"]
              == 6.6
              and Core._HOLE_PRESET_BUILTINS[
                  "1/4-20 tapped"]["threadsize"] == "1/4"
              and "M6 clearance / counterbore"
              in Guided.hole_presets_load()
              and "1/4-20 tapped" in Core.hole_presets_load()
              and Guided.hole_preset_get(
                  "M6 clearance / counterbore")["diameter"]
              == 6.6
              and Core.hole_preset_get("nope") is None
              and Guided.hole_preset_get(None) is None
              and Core.hole_preset_get(42) is None)

        check("r18s36_shown_toggle_agree",
              Core.set_hole_presets_shown(False) is False
              and Guided.hole_presets_shown() is False
              and Guided.set_hole_presets_shown(True) is True
              and Core.hole_presets_shown() is True)

        check("r18s36_multi_toggle_agree",
              Guided.set_multi_thickness_shown(False)
              is False
              and Core.multi_thickness_shown() is False
              and Core.set_multi_thickness_shown(1) is True
              and Guided.multi_thickness_shown() is True)

        check("r18s36_save_load_roundtrip_agree",
              Guided.hole_presets_save_all(
                  {"Probe preset": {"diameter": 4.2,
                                    "depth": 7.0},
                   "M6 clearance / counterbore":
                       {"diameter": 99.0},
                   "junk": 5}) is True
              and sorted(Core.hole_presets_load().keys())
              == ["1/4-20 tapped",
                  "M6 clearance / counterbore",
                  "Probe preset"]
              and Core.hole_preset_get(
                  "Probe preset")["diameter"] == 4.2
              and Guided.hole_preset_get(
                  "M6 clearance / counterbore")["diameter"]
              == 6.6
              and Core.hole_presets_save_all(None) is False)
    finally:
        try:
            Guided.set_hole_presets_shown(_shown36)
            Guided.set_multi_thickness_shown(_multi36)
            if _group36 is not None:
                _group36.SetString(
                    Core._HOLE_PRESET_PARAM_KEY, _raw36)
                App.saveParameter()
        except Exception:
            pass

    # --- R-18 slice 37: profile / tool core ---
    # Import-home decision (deliberate): App global
    # already in GuidedCore, resident helpers
    # (profile_faces / tool_shape_from_faces /
    # _detect_from_tool), segment-local names and
    # builtins; no new import, exact-import set
    # unchanged, no Guided / Sketch / SketchCore
    # import, no cycle either order.  Functions
    # only, no rebound state (writer audit).
    check("r18s37_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S37:
        check("r18s37_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s37_all_moved_names_identity",
          len(MOVED_S37) == 9
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S37),
          "moved=%d" % len(MOVED_S37))

    check("r18s37_moved_defs_live_in_guidedcore",
          all(getattr(Core, n).__module__
              == "ModernDisplayGuidedCore"
              for n in MOVED_S37))

    guided_defs37 = _top_level_defs(Guided.__file__)
    check("r18s37_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S37 if n in guided_defs37],
          "leaked=%s" % [n for n in MOVED_S37
                         if n in guided_defs37])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree37 = _ast.parse(fh.read(), Core.__file__)
    core_imports37 = []
    for node in _ast.walk(core_tree37):
        if isinstance(node, _ast.Import):
            core_imports37 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports37.append(node.module)
    check("r18s37_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports37
          and "ModernDisplaySketch" not in core_imports37
          and "ModernDisplaySketchCore" not in core_imports37
          and "SketcherGui" not in core_imports37
          and "FreeCADGui" not in core_imports37
          and "ModernDisplayPanelBase" not in core_imports37
          and sorted(set(core_imports37))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports37)))

    ok, detail = _fresh_import_order_s37(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s37_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s37(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    check("r18s37_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s37_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in MOVED_S37)
          and Core.face_normal.__globals__["App"] is Core.App
          and Core.tool_shape.__globals__["profile_faces"]
          is Core.profile_faces
          and Core.tool_shape.__globals__[
              "tool_shape_from_faces"]
          is Core.tool_shape_from_faces
          and Core.detect_operation.__globals__["tool_shape"]
          is Core.tool_shape
          and Core.detect_operation.__globals__[
              "_detect_from_tool"] is Core._detect_from_tool
          and Core.create_shape_binder.__globals__[
              "region_edges"] is Core.region_edges
          and Core.create_guided_pad.__defaults__ == (10.0,)
          and Core.pad_volume.__defaults__ is None
          and Core.face_normal.__defaults__ is None
          and Core.sketch_regions.__defaults__ is None
          and Core.region_edges.__defaults__ is None
          and Core.create_shape_binder.__defaults__ == (None,)
          and Core.tool_shape.__defaults__
          == (0.0, "Length", False, False)
          and Core.detect_operation.__defaults__
          == (0.0, "Length", False, False, None)
          and Core.detect_operation_faces.__defaults__
          == (0.0, "Length", False, False, None))

    check("r18s37_staying_code_stayed_in_guided",
          Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "guided_edit_fallback_reason"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-37 probe, fresh HOME: regions
    # InternalFace1/2 areas 100/200, edges
    # Edge1..4 / Edge5..8, tool volume 1000,
    # detect NewBody before the Pad and Cut after,
    # Pad volume 3000).
    _doc37 = App.newDocument("r18s37")
    try:
        import Part as _Part37
        _body37 = _doc37.addObject("PartDesign::Body", "Body")
        _sk37 = _doc37.addObject(
            "Sketcher::SketchObject", "Sketch")
        _body37.addObject(_sk37)
        for _x0, _x1, _y1 in ((0, 10, 10), (20, 40, 10)):
            _pts37 = [(_x0, 0), (_x1, 0),
                      (_x1, _y1), (_x0, _y1)]
            for _i37 in range(4):
                _a37 = _pts37[_i37]
                _b37 = _pts37[(_i37 + 1) % 4]
                _sk37.addGeometry(
                    _Part37.LineSegment(
                        App.Vector(_a37[0], _a37[1], 0),
                        App.Vector(_b37[0], _b37[1], 0)),
                    False)
        _doc37.recompute()
        _regs37 = Guided.sketch_regions(_sk37)
        check("r18s37_regions_and_edges_agree",
              [(n, round(a, 6)) for n, a in _regs37]
              == [("InternalFace1", 100.0),
                  ("InternalFace2", 200.0)]
              and Core.sketch_regions(_sk37) == _regs37
              and Guided.region_edges(_sk37, "InternalFace1")
              == ["Edge1", "Edge2", "Edge3", "Edge4"]
              and Core.region_edges(_sk37, "InternalFace2")
              == ["Edge5", "Edge6", "Edge7", "Edge8"]
              and Core.region_edges(_sk37, "InternalFace99")
              == []
              and Guided.sketch_regions(None) == []
              and Core.region_edges(None, "InternalFace1")
              == [])
        _binder37 = Core.create_shape_binder(
            _doc37, _body37, _sk37, [_regs37[1][0]])
        _tool37 = Guided.tool_shape(
            _sk37, [_regs37[0][0]], 10.0)
        check("r18s37_binder_tool_detect_agree",
              _binder37.TypeId == "PartDesign::ShapeBinder"
              and [(o.Name, list(subs))
                   for o, subs in _binder37.Support]
              == [("Sketch",
                   ["Edge5", "Edge6", "Edge7", "Edge8"])]
              and _tool37 is not None
              and abs(_tool37.Volume - 1000.0) < 1e-6
              and Core.detect_operation(
                  _body37, _sk37, [_regs37[0][0]], 10.0)
              == "NewBody"
              and Guided.detect_operation(
                  _body37, _sk37, [_regs37[0][0]], 10.0,
                  type_="UpToLast") == "NewBody")
        _pad37 = Guided.create_guided_pad(
            _doc37, _body37, _sk37, 10.0)
        _faces37 = Core.profile_faces(
            _sk37, [_regs37[0][0]])
        _tops37 = [f for f in _pad37.Shape.Faces
                   if abs(f.CenterOfMass.z - 10.0) < 1e-6]
        check("r18s37_pad_volume_normal_detect_agree",
              _pad37.TypeId == "PartDesign::Pad"
              and abs(float(_pad37.Length) - 10.0) < 1e-9
              and abs(Guided.pad_volume(_pad37) - 3000.0)
              < 1e-6
              and abs(Core.pad_volume(_pad37) - 3000.0)
              < 1e-6
              and Guided.pad_volume(None) is None
              and tuple(Core.face_normal(None))
              == (0.0, 0.0, 1.0)
              and bool(_tops37)
              and tuple(round(v, 6) for v in
                        Guided.face_normal(_tops37[0]))
              == (0.0, 0.0, 1.0)
              and Core.detect_operation(
                  _body37, _sk37, [_regs37[0][0]], 10.0)
              == "Cut"
              and Guided.detect_operation_faces(
                  _body37, _faces37, App.Vector(0, 0, 1),
                  10.0) == "Cut")
    finally:
        try:
            App.closeDocument(_doc37.Name)
        except Exception:
            pass

    # --- R-18 slice 38: Loft / Sweep core ---
    # Import-home decision (deliberate): resident
    # helpers (sketch_regions / open_endpoints /
    # profile_faces) and builtins only, no module
    # global at all; no new import, exact-import
    # set unchanged, no Guided / Sketch /
    # SketchCore import, no cycle either order.
    # Functions only, no rebound state (writer
    # audit).
    check("r18s38_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S38:
        check("r18s38_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s38_all_moved_names_identity",
          len(MOVED_S38) == 8
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S38),
          "moved=%d" % len(MOVED_S38))

    check("r18s38_moved_defs_live_in_guidedcore",
          all(getattr(Core, n).__module__
              == "ModernDisplayGuidedCore"
              for n in MOVED_S38))

    guided_defs38 = _top_level_defs(Guided.__file__)
    check("r18s38_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S38 if n in guided_defs38],
          "leaked=%s" % [n for n in MOVED_S38
                         if n in guided_defs38])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree38 = _ast.parse(fh.read(), Core.__file__)
    core_imports38 = []
    for node in _ast.walk(core_tree38):
        if isinstance(node, _ast.Import):
            core_imports38 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports38.append(node.module)
    check("r18s38_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports38
          and "ModernDisplaySketch" not in core_imports38
          and "ModernDisplaySketchCore" not in core_imports38
          and "SketcherGui" not in core_imports38
          and "FreeCADGui" not in core_imports38
          and "ModernDisplayPanelBase" not in core_imports38
          and sorted(set(core_imports38))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports38)))

    ok, detail = _fresh_import_order_s38(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s38_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s38(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    check("r18s38_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s38_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in MOVED_S38)
          and Core.loft_profile_reason.__globals__[
              "sketch_regions"] is Core.sketch_regions
          and Core.loft_profile_reason.__globals__[
              "open_endpoints"] is Core.open_endpoints
          and Core.sweep_profile_reason.__globals__[
              "sketch_regions"] is Core.sketch_regions
          and Core.sweep_spine_meets_profile_reason
          .__globals__["profile_faces"]
          is Core.profile_faces
          and all(getattr(Core, n).__defaults__ is None
                  and getattr(Core, n).__kwdefaults__ is None
                  for n in MOVED_S38))

    check("r18s38_staying_code_stayed_in_guided",
          Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.active_body.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "active_body"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-38 probe, fresh HOME: loft of two
    # 10x10 profiles 10 apart volume 1000, sweep
    # of a 10x10 profile along a 20 path volume
    # 2000, refusal strings as below).
    def _rect38(sk, x0, y0, x1, y1):
        import Part as _Part38
        _pts38 = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for _i38 in range(4):
            _a38 = _pts38[_i38]
            _b38 = _pts38[(_i38 + 1) % 4]
            sk.addGeometry(
                _Part38.LineSegment(
                    App.Vector(_a38[0], _a38[1], 0),
                    App.Vector(_b38[0], _b38[1], 0)),
                False)

    def _line38(sk, a, b):
        import Part as _Part38
        sk.addGeometry(
            _Part38.LineSegment(
                App.Vector(a[0], a[1], 0),
                App.Vector(b[0], b[1], 0)),
            False)

    def _sk38(doc, body, name):
        _sk = doc.addObject(
            "Sketcher::SketchObject", name)
        body.addObject(_sk)
        return _sk

    _doc38 = App.newDocument("r18s38loft")
    try:
        _body38 = _doc38.addObject(
            "PartDesign::Body", "Body")
        _sk138 = _sk38(_doc38, _body38, "Sketch1")
        _rect38(_sk138, 0, 0, 10, 10)
        _sk238 = _sk38(_doc38, _body38, "Sketch2")
        _rect38(_sk238, 0, 0, 10, 10)
        _sk238.Placement = App.Placement(
            App.Vector(0, 0, 10), App.Rotation())
        _sktwo38 = _sk38(_doc38, _body38, "SketchTwo")
        _rect38(_sktwo38, 0, 0, 10, 10)
        _rect38(_sktwo38, 20, 0, 40, 10)
        _skempty38 = _sk38(_doc38, _body38, "SketchEmpty")
        _skopen38 = _sk38(_doc38, _body38, "SketchOpen")
        _rect38(_skopen38, 0, 0, 10, 10)
        _line38(_skopen38, (20, 20), (30, 20))
        _body238 = _doc38.addObject(
            "PartDesign::Body", "Body2")
        _skother38 = _sk38(_doc38, _body238, "SketchOther")
        _rect38(_skother38, 0, 0, 5, 5)
        _doc38.recompute()
        check("r18s38_loft_reasons_agree",
              Guided.loft_profile_reason(_body38, _sk138)
              is None
              and Core.loft_profile_reason(_body38, _sk138)
              is None
              and Core.loft_profile_reason(None, None)
              == "Pick a sketch as a loft profile."
              and Guided.loft_profile_reason(
                  _body38, _sktwo38)
              == "That sketch has 2 closed regions "
              "\u2014 a loft profile needs exactly one "
              "(a region pick does not restrict a loft: "
              "the loft uses the whole sketch)."
              and Core.loft_profile_reason(
                  _body38, _skempty38)
              == "That sketch has no closed region "
              "\u2014 a loft profile needs exactly one "
              "closed region."
              and Guided.loft_profile_reason(
                  _body38, _skopen38)
              == "That sketch has open geometry "
              "\u2014 close the wire first (a stray "
              "open line breaks the loft)."
              and Core.loft_profile_reason(
                  _body38, _skother38)
              == "That sketch belongs to another Body "
              "\u2014 pick a sketch in Body."
              and Guided.sweep_profile_reason(
                  _body38, _sk138) is None
              and Core.sweep_profile_reason(
                  _body38, _sktwo38)
              == "That sketch has 2 closed regions "
              "\u2014 a sweep profile needs exactly one "
              "(a region pick does not restrict a "
              "sweep: the sweep uses the whole sketch).")
        _loft38 = Core.create_guided_loft(
            _doc38, _body38, [(_sk138, ""), (_sk238, "")])
        check("r18s38_loft_create_delta_agree",
              _loft38.TypeId == "PartDesign::AdditiveLoft"
              and _loft38.isValid()
              and _body38.Tip.Name == "Loft"
              and abs(Guided.loft_delta_volume(
                  _loft38, None) - 1000.0) < 1e-6
              and abs(Core.loft_delta_volume(
                  _loft38, None) - 1000.0) < 1e-6
              and abs(Guided.loft_delta_volume(
                  _loft38, _loft38)) < 1e-9
              and Core.loft_delta_volume(None, None)
              is None)
    finally:
        try:
            App.closeDocument(_doc38.Name)
        except Exception:
            pass

    _doc38b = App.newDocument("r18s38sweep")
    try:
        import Part as _Part38b
        _body38b = _doc38b.addObject(
            "PartDesign::Body", "Body")
        _prof38 = _sk38(_doc38b, _body38b, "Profile")
        _rect38(_prof38, 0, 0, 10, 10)
        _rot38 = App.Placement(
            App.Vector(0, 0, 0),
            App.Rotation(App.Vector(1, 0, 0), 90))
        _path38 = _sk38(_doc38b, _body38b, "Path")
        _line38(_path38, (5, 0), (5, 20))
        _path38.Placement = _rot38
        _pathoff38 = _sk38(_doc38b, _body38b, "PathOff")
        _line38(_pathoff38, (20, 0), (20, 20))
        _pathoff38.Placement = _rot38
        _pathtwo38 = _sk38(_doc38b, _body38b, "PathTwo")
        _line38(_pathtwo38, (0, 0), (10, 0))
        _line38(_pathtwo38, (10, 0), (10, 10))
        _pathclosed38 = _sk38(
            _doc38b, _body38b, "PathClosed")
        _pathclosed38.addGeometry(
            _Part38b.Circle(
                App.Vector(0, 0, 0),
                App.Vector(0, 0, 1), 5),
            False)
        _pathempty38 = _sk38(
            _doc38b, _body38b, "PathEmpty")
        _doc38b.recompute()
        _pipe38 = Guided.create_guided_sweep(
            _doc38b, _body38b,
            (_prof38, [""]), (_path38, ["Edge1"]))
        check("r18s38_sweep_reasons_create_delta_agree",
              Guided.sweep_path_reason(_body38b, _path38)
              is None
              and Core.sweep_path_reason(None, None)
              == "Pick a sketch as a sweep path."
              and Core.sweep_path_reason(
                  _body38b, _pathtwo38)
              == "That sketch has 2 edges \u2014 a "
              "sweep path needs exactly one open edge "
              "(only the first edge of a multi-edge "
              "path sketch would be swept, so the "
              "panel refuses it rather than building "
              "half a sweep)."
              and Guided.sweep_path_reason(
                  _body38b, _pathclosed38)
              == "That sketch is a closed loop \u2014 "
              "a sweep path needs an open line or "
              "curve (closed-loop paths are not in "
              "this panel yet)."
              and Core.sweep_path_reason(
                  _body38b, _pathempty38)
              == "That sketch has no path geometry "
              "\u2014 a sweep path needs a single open "
              "line or curve."
              and Guided.sweep_spine_meets_profile_reason(
                  _prof38, _path38) is None
              and Core.sweep_spine_meets_profile_reason(
                  _prof38, _pathoff38)
              == "The path does not meet the profile "
              "\u2014 the sweep would start at the "
              "profile, not on the path. Pick a path "
              "that touches the profile face."
              and Core.sweep_spine_meets_profile_reason(
                  None, None) is None
              and _pipe38.TypeId
              == "PartDesign::AdditivePipe"
              and _pipe38.isValid()
              and _body38b.Tip.Name == "Pipe"
              and abs(Core.sweep_delta_volume(
                  _pipe38, None) - 2000.0) < 1e-6
              and abs(Guided.sweep_delta_volume(
                  _pipe38, None) - 2000.0) < 1e-6
              and abs(Core.sweep_delta_volume(
                  _pipe38, _pipe38)) < 1e-9
              and Guided.sweep_delta_volume(None, None)
              is None)
    finally:
        try:
            App.closeDocument(_doc38b.Name)
        except Exception:
            pass

    # --- R-18 slice 39: tangent-chain / closed-loop ---
    # Import-home decision (deliberate): segment-
    # local names and builtins only, no module
    # global at all; no new import, exact-import
    # set unchanged, no Guided / Sketch /
    # SketchCore import, no cycle either order.
    # Functions only, no rebound state (writer
    # audit).  The removed-volume trio and the
    # warn / scrub pair stay in Guided.
    check("r18s39_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S39:
        check("r18s39_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s39_all_moved_names_identity",
          len(MOVED_S39) == 8
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S39),
          "moved=%d" % len(MOVED_S39))

    check("r18s39_moved_defs_live_in_guidedcore",
          all(getattr(Core, n).__module__
              == "ModernDisplayGuidedCore"
              for n in MOVED_S39))

    guided_defs39 = _top_level_defs(Guided.__file__)
    check("r18s39_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S39 if n in guided_defs39],
          "leaked=%s" % [n for n in MOVED_S39
                         if n in guided_defs39])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree39 = _ast.parse(fh.read(), Core.__file__)
    core_imports39 = []
    for node in _ast.walk(core_tree39):
        if isinstance(node, _ast.Import):
            core_imports39 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports39.append(node.module)
    check("r18s39_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports39
          and "ModernDisplaySketch" not in core_imports39
          and "ModernDisplaySketchCore" not in core_imports39
          and "SketcherGui" not in core_imports39
          and "FreeCADGui" not in core_imports39
          and "ModernDisplayPanelBase" not in core_imports39
          and sorted(set(core_imports39))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports39)))

    ok, detail = _fresh_import_order_s39(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s39_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s39(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    check("r18s39_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s39_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in MOVED_S39)
          and Core.tangent_chain_edges.__globals__[
              "_edge_tangent_at"] is Core._edge_tangent_at
          and Core.tangent_chain_faces.__globals__[
              "_face_normal_at"] is Core._face_normal_at
          and Core.closed_loop_coincides.__globals__[
              "closed_loop_distinct"]
          is Core.closed_loop_distinct
          and Core._edge_tangent_at.__globals__[
              "_unit"] is Core._unit
          and Core._face_normal_at.__globals__[
              "_unit"] is Core._unit
          and Core.tangent_chain_edges.__defaults__
          == (0.0001, 0.0001)
          and Core.tangent_chain_faces.__defaults__
          == (0.0001, 0.0001)
          and all(getattr(Core, n).__defaults__ is None
                  and getattr(Core, n).__kwdefaults__ is None
                  for n in MOVED_S39
                  if n not in ("tangent_chain_edges",
                               "tangent_chain_faces"))
          and Core.tangent_chain_edges.__kwdefaults__ is None
          and Core.tangent_chain_faces.__kwdefaults__ is None)

    check("r18s39_staying_code_stayed_in_guided",
          Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.ensure_body.__module__
          == "ModernDisplayGuided"
          and Guided.active_body.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "ensure_body")
          and not hasattr(Core, "active_body")
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "create_sketch"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-39 probe, fresh HOME: closed-loop
    # distinct 12 / 3, tangent chains on a plain
    # and a filleted 10 mm box as below).
    check("r18s39_closed_loop_agree",
          Guided.closed_loop_distinct(
              "circ", "Spacing", 30, 14) == 12
          and Core.closed_loop_distinct(
              "circ", "Spacing", 30, 14) == 12
          and Guided.closed_loop_coincides(
              "circ", "Spacing", 30, 14) is True
          and Core.closed_loop_distinct(
              "circ", "Spacing", 120, 5) == 3
          and Core.closed_loop_coincides(
              "circ", "Spacing", 120, 5) is True
          and Guided.closed_loop_distinct(
              "circ", "Extent", 360, 12) == 12
          and Guided.closed_loop_coincides(
              "circ", "Extent", 360, 12) is False
          and Core.closed_loop_distinct(
              "circ", "Spacing", 90, 4) == 4
          and Core.closed_loop_coincides(
              "circ", "Spacing", 90, 4) is False
          and Guided.closed_loop_distinct(
              "rect", "Spacing", 30, 14) is None
          and Guided.closed_loop_coincides(
              "rect", "Spacing", 30, 14) is False
          and Core.closed_loop_distinct(
              None, None, None, None) is None
          and Core.closed_loop_coincides(
              None, None, None, None) is False)

    import Part as _Part39
    _box39 = _Part39.makeBox(10, 10, 10)
    _fil39 = _box39.makeFillet(2, [_box39.Edges[0]])
    check("r18s39_tangent_edges_agree",
          Guided.tangent_chain_edges(_box39, "Edge1")
          == ["Edge1"]
          and Core.tangent_chain_edges(_box39, "Edge1")
          == ["Edge1"]
          and Guided.tangent_chain_edges(_fil39, "Edge1")
          == ["Edge7", "Edge5", "Edge1"]
          and Core.tangent_chain_edges(_fil39, "Edge1")
          == ["Edge7", "Edge5", "Edge1"]
          and Core.tangent_chain_edges(_fil39, "Edge5")
          == ["Edge1", "Edge5", "Edge7"]
          and Guided.tangent_chain_edges(None, "Edge1")
          == []
          and Core.tangent_chain_edges(_box39, "Edge99")
          == []
          and Guided._unit(App.Vector(3, 0, 0))
          == App.Vector(1, 0, 0)
          and Core._unit(App.Vector(0, 0, 0)) is None
          and Core._unit(None) is None
          and Guided._edge_tangent_at(
              _box39.Edges[0],
              _box39.Edges[0].FirstParameter)
          == App.Vector(0, 0, 1)
          and Core._edge_tangent_at(None, 0) is None)

    _doc39 = App.newDocument("r18s39subtractive")
    try:
        _body39 = _doc39.addObject(
            "PartDesign::Body", "Body")
        _pad39 = _doc39.addObject(
            "PartDesign::Pad", "Pad")
        _body39.addObject(_pad39)
        _pocket39 = _doc39.addObject(
            "PartDesign::Pocket", "Pocket")
        _body39.addObject(_pocket39)
        _fillet39 = _doc39.addObject(
            "PartDesign::Fillet", "Fillet")
        _body39.addObject(_fillet39)
        check("r18s39_tangent_faces_subtractive_agree",
              Guided.tangent_chain_faces(_box39, "Face1")
              == ["Face1"]
              and Core.tangent_chain_faces(_box39, "Face1")
              == ["Face1"]
              and Guided.tangent_chain_faces(_fil39, "Face1")
              == ["Face1", "Face3", "Face6"]
              and Core.tangent_chain_faces(_fil39, "Face1")
              == ["Face1", "Face3", "Face6"]
              and Core.tangent_chain_faces(_fil39, "Face6")
              == ["Face6", "Face3", "Face1"]
              and Guided.tangent_chain_faces(None, "Face1")
              == []
              and Core.tangent_chain_faces(_box39, "Face99")
              == []
              and Guided._face_normal_at(
                  _box39.Faces[0],
                  _box39.Faces[0].CenterOfMass)
              == App.Vector(-1, 0, 0)
              and Core._face_normal_at(None, None) is None
              and Guided._is_subtractive_feature(
                  _pad39) is False
              and Core._is_subtractive_feature(
                  _pocket39) is True
              and Guided._is_subtractive_feature(
                  _fillet39) is True
              and Core._is_subtractive_feature(
                  _body39) is False
              and Core._is_subtractive_feature(None)
              is False)
    finally:
        try:
            App.closeDocument(_doc39.Name)
        except Exception:
            pass

    # --- R-18 slice 40: face / base helpers + create ---
    # Import-home decision (deliberate): the Part
    # global (already imported in GuidedCore),
    # segment-local names and builtins only; no
    # new import, exact-import set unchanged, no
    # Guided / Sketch / SketchCore import, no
    # cycle either order.  Functions only, no
    # rebound state (writer audit).  The
    # removed-volume trio and the warn / scrub
    # pair stay in Guided.
    check("r18s40_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S40:
        check("r18s40_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s40_all_moved_names_identity",
          len(MOVED_S40) == 11
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S40),
          "moved=%d" % len(MOVED_S40))

    check("r18s40_moved_defs_live_in_guidedcore",
          all(getattr(Core, n).__module__
              == "ModernDisplayGuidedCore"
              for n in MOVED_S40))

    guided_defs40 = _top_level_defs(Guided.__file__)
    check("r18s40_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S40 if n in guided_defs40],
          "leaked=%s" % [n for n in MOVED_S40
                         if n in guided_defs40])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree40 = _ast.parse(fh.read(), Core.__file__)
    core_imports40 = []
    for node in _ast.walk(core_tree40):
        if isinstance(node, _ast.Import):
            core_imports40 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports40.append(node.module)
    check("r18s40_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports40
          and "ModernDisplaySketch" not in core_imports40
          and "ModernDisplaySketchCore" not in core_imports40
          and "SketcherGui" not in core_imports40
          and "FreeCADGui" not in core_imports40
          and "ModernDisplayPanelBase" not in core_imports40
          and sorted(set(core_imports40))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports40)))

    ok, detail = _fresh_import_order_s40(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s40_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s40(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    check("r18s40_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s40_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in MOVED_S40)
          and Core.chamfer_edge_to_base.__globals__[
              "fillet_edge_to_base"] is Core.fillet_edge_to_base
          and Core.chamfer_face_to_base.__globals__[
              "fillet_face_to_base"] is Core.fillet_face_to_base
          and Core.shell_face_to_base.__globals__[
              "fillet_face_to_base"] is Core.fillet_face_to_base
          and Core.fillet_edge_to_base.__defaults__ == (0.0001,)
          and Core.fillet_face_to_base.__defaults__ == (0.0001,)
          and Core.chamfer_edge_to_base.__defaults__ == (0.0001,)
          and Core.chamfer_face_to_base.__defaults__ == (0.0001,)
          and Core.shell_face_to_base.__defaults__ == (0.0001,)
          and Core.create_guided_fillet.__defaults__ == (1.0,)
          and Core.create_guided_chamfer.__defaults__
          == (1.0, "Equal distance", 0.0, 45.0, False)
          and Core.create_guided_shell.__defaults__
          == (1.0, "Inside", None)
          and all(getattr(Core, n).__defaults__ is None
                  for n in ("enclosed_hollow_volume",
                            "full_round_for_face", "face_edges"))
          and all(getattr(Core, n).__kwdefaults__ is None
                  for n in MOVED_S40))

    check("r18s40_staying_code_stayed_in_guided",
          Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.active_body.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "active_body")
          and not hasattr(Core, "route_click_to_sketch_region"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-40 probe, fresh HOME: hollow wall
    # 488 / 784 on a 10 mm box, full-round radius
    # 3.9 width 10 on a 20x10x4 plate top face,
    # base mapping on a filleted box, create
    # volumes 997.853982 / 995 / 424).
    import Part as _Part40
    _box40 = _Part40.makeBox(10, 10, 10)
    _plate40 = _Part40.makeBox(20, 10, 4)
    _full40 = Core.full_round_for_face(
        _plate40.Faces[5], _plate40)
    check("r18s40_hollow_fullround_face_edges_agree",
          abs(Guided.enclosed_hollow_volume(_box40, 1.0)
              - 488.0) < 1e-6
          and abs(Core.enclosed_hollow_volume(_box40, 2.0)
                  - 784.0) < 1e-6
          and Guided.enclosed_hollow_volume(None, 1.0) is None
          and Core.enclosed_hollow_volume(_box40, 0) is None
          and _full40 is not None
          and _full40[0] == ["Edge12", "Edge10"]
          and abs(_full40[1] - 3.9) < 1e-9
          and abs(_full40[2] - 10.0) < 1e-9
          and _full40[3] == ["Face4", "Face3"]
          and Guided.full_round_for_face(None, _plate40) is None
          and Guided.face_edges(_box40, "Face1")
          == ["Edge1", "Edge2", "Edge3", "Edge4"]
          and Core.face_edges(_box40, "Face6")
          == ["Edge2", "Edge6", "Edge10", "Edge12"]
          and Core.face_edges(_box40, "Edge1") == []
          and Guided.face_edges(_box40, "Face99") == []
          and Core.face_edges(_box40, None) == [])

    _fil40 = _box40.makeFillet(2, [_box40.Edges[0]])
    check("r18s40_base_mapping_agree",
          Guided.fillet_edge_to_base(_fil40.Edges[0], _box40)
          == ["Edge2"]
          and Core.fillet_edge_to_base(_fil40.Edges[1], _box40)
          == []
          and Core.chamfer_edge_to_base(_fil40.Edges[0], _box40)
          == ["Edge2"]
          and Guided.fillet_face_to_base(_fil40.Faces[0], _box40)
          == "Face1"
          and Core.fillet_face_to_base(_fil40.Faces[2], _box40)
          is None
          and Core.chamfer_face_to_base(_fil40.Faces[0], _box40)
          == "Face1"
          and Guided.shell_face_to_base(_fil40.Faces[1], _box40)
          == "Face6"
          and Core.shell_face_to_base(_fil40.Faces[2], _box40)
          is None
          and Guided.fillet_edge_to_base(None, _box40) == []
          and Core.fillet_face_to_base(None, _box40) is None)

    def _base40(docname):
        _doc = App.newDocument(docname)
        _body = _doc.addObject("PartDesign::Body", "Body")
        _base = _doc.addObject(
            "PartDesign::AdditiveBox", "Box")
        _body.addObject(_base)
        _base.Length = 10.0
        _base.Width = 10.0
        _base.Height = 10.0
        _doc.recompute()
        return _doc, _body, _base

    _doc40, _body40, _baseobj40 = _base40("r18s40fillet")
    try:
        _feat40 = Guided.create_guided_fillet(
            _doc40, _body40, _baseobj40, ["Edge1"], 1.0)
        _fil_ok40 = (
            _feat40.TypeId == "PartDesign::Fillet"
            and _feat40.isValid()
            and abs(float(_feat40.Shape.Volume)
                    - 997.853982) < 1e-6)
    finally:
        try:
            App.closeDocument(_doc40.Name)
        except Exception:
            pass
    _doc40, _body40, _baseobj40 = _base40("r18s40chamfer")
    try:
        _feat40 = Core.create_guided_chamfer(
            _doc40, _body40, _baseobj40, ["Edge1"], 1.0)
        _cham_ok40 = (
            _feat40.TypeId == "PartDesign::Chamfer"
            and _feat40.ChamferType == "Equal distance"
            and _feat40.isValid()
            and abs(float(_feat40.Shape.Volume) - 995.0) < 1e-6)
    finally:
        try:
            App.closeDocument(_doc40.Name)
        except Exception:
            pass
    check("r18s40_create_fillet_chamfer_agree",
          _fil_ok40 and _cham_ok40)

    _doc40, _body40, _baseobj40 = _base40("r18s40shell")
    try:
        _feat40 = Guided.create_guided_shell(
            _doc40, _body40, _baseobj40, ["Face6"], 1.0)
        check("r18s40_create_shell_agree",
              _feat40.TypeId == "PartDesign::Thickness"
              and _feat40.Mode == "Skin"
              and _feat40.Reversed is True
              and _feat40.isValid()
              and abs(float(_feat40.Shape.Volume) - 424.0) < 1e-6
              and len(_feat40.Shape.Faces) == 11)
    finally:
        try:
            App.closeDocument(_doc40.Name)
        except Exception:
            pass


    # --- R-18 slice 41: S14 visibility helpers ---
    # Import-home decision (deliberate): the guarded
    # inner SketcherGui import in
    # set_geometry_visual_layer moved verbatim; it is
    # attempted only when called and fails headless
    # (returns False), so SketchCore import-time and
    # headless behaviour is unchanged and only its
    # exact-import witness set gains SketcherGui.
    # slice_active / set_slice stay in Sketch (Gui
    # global).  GuidedCore import surface unchanged.
    check("r18s41_sketchcore_module_imports",
          SCore.__name__ == "ModernDisplaySketchCore"
          and _os.path.basename(SCore.__file__)
          == "ModernDisplaySketchCore.py",
          SCore.__file__)

    for name in MOVED_S41:
        check("r18s41_identity_" + name,
              getattr(Sketch, name) is getattr(SCore, name))

    check("r18s41_all_moved_names_identity",
          len(MOVED_S41) == 13
          and all(getattr(Sketch, n) is getattr(SCore, n)
                  for n in MOVED_S41),
          "moved=%d" % len(MOVED_S41))

    check("r18s41_moved_defs_live_in_sketchcore",
          all(getattr(SCore, n).__module__
              == "ModernDisplaySketchCore"
              for n in MOVED_S41[4:])
          and SCore._VIS_HIDDEN_LAYER == 2
          and SCore._VIS_NORMAL_LAYER == 0
          and SCore._VIS_CATEGORIES
          == ("Profile", "Points", "Dimensions",
              "Constraints", "Projected", "Construction"))

    sketch_defs41 = _top_level_defs(Sketch.__file__)
    check("r18s41_sketch_source_has_no_moved_defs",
          not [n for n in MOVED_S41 if n in sketch_defs41],
          "leaked=%s" % [n for n in MOVED_S41
                         if n in sketch_defs41])

    with open(SCore.__file__, encoding="utf-8") as fh:
        score_tree41 = _ast.parse(fh.read(), SCore.__file__)
    score_imports41 = []
    for node in _ast.walk(score_tree41):
        if isinstance(node, _ast.Import):
            score_imports41 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            score_imports41.append(node.module)
    check("r18s41_sketchcore_exact_imports",
          "ModernDisplaySketch" not in score_imports41
          and "ModernDisplayGuided" not in score_imports41
          and "FreeCADGui" not in score_imports41
          and sorted(set(score_imports41))
          == ["FreeCAD", "ModernDisplayAssumptions",
              "ModernDisplayGuidedCore",
              "ModernDisplayParameters",
              "ModernDisplayRegistry", "Part",
              "Sketcher", "SketcherGui", "glob",
              "itertools", "math"],
          "imports=%s" % sorted(set(score_imports41)))

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree41 = _ast.parse(fh.read(), Core.__file__)
    core_imports41 = []
    for node in _ast.walk(core_tree41):
        if isinstance(node, _ast.Import):
            core_imports41 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports41.append(node.module)
    check("r18s41_guidedcore_exact_imports",
          "ModernDisplaySketch" not in core_imports41
          and "ModernDisplaySketchCore" not in core_imports41
          and "ModernDisplayGuided" not in core_imports41
          and "SketcherGui" not in core_imports41
          and "FreeCADGui" not in core_imports41
          and sorted(set(core_imports41))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports41)))

    ok, detail = _fresh_import_order_s41(
        "ModernDisplaySketchCore", "ModernDisplaySketch")
    check("r18s41_fresh_sketchcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s41(
        "ModernDisplaySketch", "ModernDisplaySketchCore")
    check("r18s41_fresh_sketch_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s41_globals_and_defaults",
          all(getattr(SCore, n).__globals__ is SCore.__dict__
              for n in MOVED_S41[4:])
          and SCore.set_geometry_visual_layer.__globals__[
              "geometry_visual_layer"]
          is SCore.geometry_visual_layer
          and SCore.set_sketch_category_visible.__globals__[
              "set_geometry_visual_layer"]
          is SCore.set_geometry_visual_layer
          and SCore.category_constraint_indices.__globals__[
              "all_dimensional_constraint_indices"]
          is SCore.all_dimensional_constraint_indices
          and SCore.set_sketch_category_visible.__defaults__
          == (None,)
          and all(getattr(SCore, n).__defaults__ is None
                  and getattr(SCore, n).__kwdefaults__ is None
                  for n in MOVED_S41[4:]
                  if n != "set_sketch_category_visible")
          and SCore.set_sketch_category_visible.__kwdefaults__
          is None)

    check("r18s41_staying_code_stayed_in_sketch",
          Sketch.slice_active.__module__
          == "ModernDisplaySketch"
          and Sketch.set_slice.__module__
          == "ModernDisplaySketch"
          and Sketch.sketch_in_edit.__module__
          == "ModernDisplaySketch"
          and Sketch.finish_sketch.__module__
          == "ModernDisplaySketch"
          and not hasattr(SCore, "slice_active")
          and not hasattr(SCore, "set_slice")
          and not hasattr(SCore, "sketch_in_edit")
          and not hasattr(SCore, "finish_sketch"))

    import Sketcher as _Sketcher41
    _doc41 = App.newDocument("r18s41")
    try:
        _sk41 = _doc41.addObject(
            "Sketcher::SketchObject", "Sketch")
        _sk41.addGeometry(
            _Part.LineSegment(App.Vector(0, 0, 0),
                              App.Vector(10, 0, 0)), False)
        _sk41.addGeometry(
            _Part.LineSegment(App.Vector(10, 0, 0),
                              App.Vector(10, 10, 0)), False)
        _sk41.addGeometry(
            _Part.Point(App.Vector(5, 5, 0)), False)
        _sk41.addGeometry(
            _Part.LineSegment(App.Vector(0, 20, 0),
                              App.Vector(10, 20, 0)), True)
        _sk41.addConstraint(
            _Sketcher41.Constraint("Horizontal", 0))
        _sk41.addConstraint(
            _Sketcher41.Constraint("Distance", 0, 10.0))
        _sk41.addConstraint(
            _Sketcher41.Constraint("DistanceY", 1, 10.0))
        _doc41.recompute()

        check("r18s41_constants_agree",
              Sketch._VIS_HIDDEN_LAYER
              == SCore._VIS_HIDDEN_LAYER == 2
              and Sketch._VIS_NORMAL_LAYER
              == SCore._VIS_NORMAL_LAYER == 0
              and Sketch._VIS_LAYER_EXTENSION
              == SCore._VIS_LAYER_EXTENSION
              and Sketch._VIS_CATEGORIES
              is SCore._VIS_CATEGORIES)

        _expected_geo41 = {"Profile": [0, 1], "Points": [2],
                           "Dimensions": [], "Constraints": [],
                           "Projected": [],
                           "Construction": [3], "Bogus": []}
        check("r18s41_category_geo_ids_agree",
              all(Sketch.category_geo_ids(_sk41, c) == v
                  and SCore.category_geo_ids(_sk41, c) == v
                  for c, v in _expected_geo41.items())
              and [Sketch.geometry_stable_id(_sk41, g)
                   for g in range(4)]
              == [SCore.geometry_stable_id(_sk41, g)
                  for g in range(4)])

        _con_ok41 = (
            Sketch.category_constraint_indices(
                _sk41, "Dimensions") == [1, 2]
            and SCore.category_constraint_indices(
                _sk41, "Dimensions") == [1, 2]
            and Sketch.category_constraint_indices(
                _sk41, "Constraints") == [0]
            and SCore.category_constraint_indices(
                _sk41, "Constraints") == [0]
            and Sketch.sketch_visibility_state(_sk41)
            == SCore.sketch_visibility_state(_sk41)
            == {c: True for c in SCore._VIS_CATEGORIES})
        _con_ok41 = _con_ok41 and (
            Sketch.set_constraint_category_visible(
                _sk41, "Dimensions", False) is True
            and [bool(_sk41.getVirtualSpace(i))
                 for i in range(3)] == [False, True, True]
            and SCore.sketch_category_visible(
                _sk41, "Dimensions") is False
            and Sketch.sketch_category_visible(
                _sk41, "Constraints") is True
            and SCore.set_constraint_category_visible(
                _sk41, "Dimensions", True) is True
            and [bool(_sk41.getVirtualSpace(i))
                 for i in range(3)] == [False, False, False])
        check("r18s41_constraint_visibility_agree", _con_ok41)

        _restore41 = {}
        _layer_ok41 = (
            Sketch.set_sketch_category_visible(
                _sk41, "Profile", False, _restore41) is True
            and [SCore.geometry_visual_layer(_sk41, g)
                 for g in range(4)] == [2, 2, 0, 0]
            and Sketch.sketch_category_visible(
                _sk41, "Profile") is False
            and SCore.sketch_category_visible(
                _sk41, "Profile") is False
            and SCore.set_sketch_category_visible(
                _sk41, "Profile", True, _restore41) is True
            and [Sketch.geometry_visual_layer(_sk41, g)
                 for g in range(4)] == [0, 0, 0, 0]
            and SCore.sketch_visibility_state(_sk41)
            == {c: True for c in SCore._VIS_CATEGORIES})
        check("r18s41_geometry_layer_agree", _layer_ok41,
              "layers=%s restore=%s"
              % ([SCore.geometry_visual_layer(_sk41, g)
                  for g in range(4)], _restore41))

        check("r18s41_junk_agree",
              Sketch.geometry_visual_layer(None, 0) == 0
              and SCore.geometry_stable_id(None, 3) == 3
              and SCore.category_geo_ids(None, "Profile") == []
              and Sketch.category_constraint_indices(
                  None, "Dimensions") == []
              and SCore.sketch_category_visible(
                  None, "Profile") is True
              and Sketch.set_geometry_visual_layer(
                  None, 0, 2) is False
              and SCore.set_sketch_category_visible(
                  None, "Profile", False) is True
              and Sketch.set_constraint_category_visible(
                  None, "Dimensions", False) is True
              and SCore.set_sketch_category_visible(
                  _sk41, "Dimensions", False) is False
              and Sketch.set_constraint_category_visible(
                  _sk41, "Profile", False) is False)
    finally:
        try:
            App.closeDocument(_doc41.Name)
        except Exception:
            pass

    # --- R-18 slice 42: edit-snapshot helpers + midplane ---
    # Import-home decision (deliberate): GuidedCore-
    # resident helpers (sketch_regions / region_edges,
    # get_bodies), segment-local names and builtins
    # only -- no module global at all; no new import,
    # exact-import set unchanged (import surface
    # frozen for the parallel lanes), no Guided /
    # Sketch / SketchCore import, no cycle either
    # order.  Functions only, no rebound state
    # (writer audit).  The edit-snapshot remainder
    # (Registry maps, Gui-global helpers, rebound
    # LAST_GUIDED_EDIT_FALLBACK, monkeypatched
    # edit_snapshot_for_feature) stays in Guided.
    check("r18s42_guidedcore_module_imports",
          Core.__name__ == "ModernDisplayGuidedCore"
          and _os.path.basename(Core.__file__)
          == "ModernDisplayGuidedCore.py",
          Core.__file__)

    for name in MOVED_S42:
        check("r18s42_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s42_all_moved_names_identity",
          len(MOVED_S42) == 15
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S42),
          "moved=%d" % len(MOVED_S42))

    check("r18s42_moved_defs_live_in_guidedcore",
          all(getattr(Core, n).__module__
              == "ModernDisplayGuidedCore"
              for n in MOVED_S42))

    guided_defs42 = _top_level_defs(Guided.__file__)
    check("r18s42_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S42 if n in guided_defs42],
          "leaked=%s" % [n for n in MOVED_S42
                         if n in guided_defs42])

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree42 = _ast.parse(fh.read(), Core.__file__)
    core_imports42 = []
    for node in _ast.walk(core_tree42):
        if isinstance(node, _ast.Import):
            core_imports42 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports42.append(node.module)
    check("r18s42_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports42
          and "ModernDisplaySketch" not in core_imports42
          and "ModernDisplaySketchCore" not in core_imports42
          and "SketcherGui" not in core_imports42
          and "FreeCADGui" not in core_imports42
          and "ModernDisplayPanelBase" not in core_imports42
          and "ModernDisplayRegistry" not in core_imports42
          and sorted(set(core_imports42))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports42)))

    ok, detail = _fresh_import_order_s42(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s42_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s42(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    check("r18s42_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s42_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in MOVED_S42)
          and Core._profile_link_parts.__globals__[
              "_binder_profile_parts"]
          is Core._binder_profile_parts
          and Core.sketch_consumers.__globals__[
              "_profile_link_parts"]
          is Core._profile_link_parts
          and Core.sketch_consumers.__globals__["get_bodies"]
          is Core.get_bodies
          and Core.flow_return_target.__globals__[
              "sketch_consumers"] is Core.sketch_consumers
          and Core._whole_sketch_link.__globals__["_link_pair"]
          is Core._link_pair
          and Core._split_body_tool.__globals__["_link_pair"]
          is Core._link_pair
          and Core._binder_profile_parts.__globals__[
              "sketch_regions"] is Core.sketch_regions
          and Core._binder_profile_parts.__globals__[
              "region_edges"] is Core.region_edges
          and all(getattr(Core, n).__defaults__ is None
                  for n in MOVED_S42)
          and all(getattr(Core, n).__kwdefaults__ is None
                  for n in MOVED_S42))

    check("r18s42_staying_code_stayed_in_guided",
          Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided._announce_guided_edit_fallback.__module__
          == "ModernDisplayGuided"
          and Guided._edit_snapshot_dict.__module__
          == "ModernDisplayGuided"
          and Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and isinstance(Guided.LAST_GUIDED_EDIT_FALLBACK, dict)
          and isinstance(Guided._GUIDED_EDIT_KIND, dict)
          and isinstance(Guided._GUIDED_EDIT_COMMAND, dict)
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "_announce_guided_edit_fallback")
          and not hasattr(Core, "_edit_snapshot_dict")
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "LAST_GUIDED_EDIT_FALLBACK")
          and not hasattr(Core, "_GUIDED_EDIT_KIND")
          and not hasattr(Core, "_GUIDED_EDIT_COMMAND"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-42 probe, fresh HOME: midplane SideType
    # read + Midplane fallback, symmetric pad bbox
    # z -2.5..2.5 at volume 500, link pair shapes,
    # broken-link names, binder region recovery
    # ['InternalFace1'], consumers [Pad, Pad2]).
    class _Fake42(object):
        def __init__(self, name="Fake", derived=(), **kw):
            self.Name = name
            self._derived = derived
            for _k, _v in kw.items():
                setattr(self, _k, _v)

        def isDerivedFrom(self, type_id):
            return type_id in self._derived

    _sk42 = _Fake42("Sketch",
                    derived=("Sketcher::SketchObject",))
    _fc42 = _Fake42("Box", derived=("Part::Feature",))
    _feat42 = _Fake42(SideType="One side")
    Guided.write_side_type(_feat42, "Symmetric")
    check("r18s42_midplane_write_agree",
          Guided.feature_midplane(
              _Fake42(SideType="Symmetric")) is True
          and Core.feature_midplane(
              _Fake42(SideType="One side")) is False
          and Guided.feature_midplane(
              _Fake42(Midplane=True)) is True
          and Core.feature_midplane(_Fake42()) is False
          and Core.feature_midplane(None) is False
          and _feat42.SideType == "Symmetric"
          and Core.feature_midplane(_feat42) is True)

    check("r18s42_link_helpers_agree",
          Guided._linksub_pair((_sk42, ["Edge1", "Edge2"]))
          == ["Sketch", "Edge1"]
          and Core._linksub_pair((_sk42, [])) is None
          and Core._linksub_pair(None) is None
          and Guided._link_pair((_sk42, ["Edge1"]))
          == ["Sketch", "Edge1"]
          and Core._link_pair((_sk42, [])) == ["Sketch", ""]
          and Core._link_pair((None, ["E"])) is None
          and Guided._link_sub_count((_sk42, ["a", "b", "c"]))
          == 3
          and Core._link_sub_count(None) == 0
          and Guided._whole_sketch_link((_sk42, []))
          == ["Sketch", ""]
          and Core._whole_sketch_link(
              (_sk42, ["InternalFace1"])) is None
          and Core._whole_sketch_link((_fc42, [])) is None)

    _binder42 = _Fake42(
        "Binder", derived=("PartDesign::ShapeBinder",),
        Support=[(_sk42, ["Edge1", "?InternalFace1"])])
    check("r18s42_axis_hole_broken_friendly_agree",
          Guided._axis_snapshot_parts(
              _Fake42(ReferenceAxis=(_sk42, ["Edge2"])))
          == ("Sketch", "Edge2")
          and Core._axis_snapshot_parts(
              _Fake42(ReferenceAxis=None)) is None
          and Guided._hole_face_parts(
              _Fake42(AttachmentSupport=[(_fc42, ["Face3"])]))
          == ("Box", "Face3")
          and Core._hole_face_parts(
              _Fake42(AttachmentSupport=[(_sk42, ["Face1"])]))
          is None
          and Guided.stored_profile_link_broken(
              _Fake42(Profile=(_sk42, ["?InternalFace2"])))
          == "InternalFace2"
          and Core.stored_profile_link_broken(
              _Fake42(Profile=(_binder42, [])))
          == "InternalFace1"
          and Core.stored_profile_link_broken(
              _Fake42(Profile=(_sk42, ["InternalFace1"])))
          is None
          and Guided._friendly_type_name(
              "PartDesign::AdditiveBox") == "additive box"
          and Core._friendly_type_name("") == "feature"
          and Core._friendly_type_name(None) == "feature")

    class _Doc42(object):
        def __init__(self, objs):
            self._objs = objs

        def getObject(self, name):
            return self._objs.get(name)

    class _Body42(object):
        def __init__(self, objs):
            self._objs = objs

        def hasObject(self, obj):
            return obj in self._objs

    _plane42 = _Fake42("Plane", TypeId="PartDesign::Plane")
    _target42 = _Fake42("Pad", TypeId="PartDesign::Pad")
    _fdoc42 = _Doc42({"Plane": _plane42, "Pad": _target42})
    _fbody42 = _Body42([_plane42, _target42])
    _split42 = _Fake42(
        "Pocket", TypeId="PartDesign::Pocket",
        Label="Split Body", Type="UpToFace",
        UpToFace=(_plane42, [""]), Document=_fdoc42)
    _splitf42 = _Fake42(
        "Pocket2", TypeId="PartDesign::Pocket",
        Label="Split Body", Type="UpToFace",
        UpToFace=(_target42, ["Face6"]), Document=_fdoc42)
    check("r18s42_split_tool_agree",
          Guided._split_body_tool(_split42, _fbody42)
          == ["plane", "Plane"]
          and Core._split_body_tool(_splitf42, _fbody42)
          == ["face", ["Pad", "Face6"]]
          and Core._split_body_tool(
              _Fake42(TypeId="PartDesign::Pad"),
              _fbody42) is None
          and Core._split_body_tool(_split42, None) is None
          and Guided._split_body_tool(None, None) is None)

    import Part as _Part42
    _doc42 = App.newDocument("r18s42")
    try:
        _body42 = _doc42.addObject("PartDesign::Body", "Body")
        _sketch42 = _body42.newObject(
            "Sketcher::SketchObject", "Sketch")
        _pts42 = [(0, 0), (10, 0), (10, 10), (0, 10)]
        for _i42 in range(4):
            _a42 = _pts42[_i42]
            _b42 = _pts42[(_i42 + 1) % 4]
            _sketch42.addGeometry(_Part42.LineSegment(
                App.Vector(_a42[0], _a42[1], 0),
                App.Vector(_b42[0], _b42[1], 0)), False)
        _doc42.recompute()
        _pad42 = _body42.newObject("PartDesign::Pad", "Pad")
        _pad42.Profile = _sketch42
        _pad42.Length = 5.0
        _doc42.recompute()
        _s42, _subs42, _b42 = Core._profile_link_parts(_pad42)
        _profile_ok42 = (
            _s42 is not None and _s42.Name == "Sketch"
            and _subs42 == [] and _b42 is None
            and abs(float(_pad42.Shape.Volume) - 500.0) < 1e-6
            and Core.feature_midplane(_pad42) is False)
        Guided.write_side_type(_pad42, "Symmetric")
        _doc42.recompute()
        _sym_ok42 = (
            Core.feature_midplane(_pad42) is True
            and abs(float(_pad42.Shape.BoundBox.ZMin)
                    + 2.5) < 1e-6
            and abs(float(_pad42.Shape.BoundBox.ZMax)
                    - 2.5) < 1e-6)
        Core.write_side_type(_pad42, "One side")
        _doc42.recompute()
        _binder_obj42 = _doc42.addObject(
            "PartDesign::ShapeBinder", "Binder")
        _binder_obj42.Support = (
            _sketch42, ["Edge1", "Edge2", "Edge3", "Edge4"])
        _doc42.recompute()
        _bs42, _bsubs42 = Guided._binder_profile_parts(
            _binder_obj42)
        _pad2_42 = _body42.newObject("PartDesign::Pad", "Pad2")
        _pad2_42.Profile = _binder_obj42
        _pad2_42.Length = 2.0
        _doc42.recompute()
        _s2_42, _subs2_42, _b2_42 = (
            Guided._profile_link_parts(_pad2_42))
        check("r18s42_binder_profile_consumers_agree",
              _profile_ok42 and _sym_ok42
              and _bs42 is not None
              and _bs42.Name == "Sketch"
              and _bsubs42 == ["InternalFace1"]
              and _s2_42 is not None
              and _s2_42.Name == "Sketch"
              and _b2_42 is not None
              and _b2_42.Name == "Binder"
              and [c.Name for c in
                   Core.sketch_consumers(_sketch42)]
              == ["Pad", "Pad2"]
              and Guided.flow_return_target(
                  _sketch42).Name == "Pad2"
              and Core.sketch_consumers(None) == []
              and Core.stored_profile_link_broken(
                  _pad42) is None)
    finally:
        try:
            App.closeDocument(_doc42.Name)
        except Exception:
            pass

    # --- R-18 slice 43: command classes in Commands ---
    # Import-home decision (deliberate): direct imports
    # from Packs / DeleteGuard / Selection, never Cmd;
    # lazy inner imports verbatim.  No rebound state,
    # no monkeypatch writers.  Registry still names
    # ModernDisplayCmd; InitGui registers from Cmd.
    import ModernDisplayCommands as Commands

    check("r18s43_commands_module_imports",
          Commands.__name__ == "ModernDisplayCommands"
          and _os.path.basename(Commands.__file__)
          == "ModernDisplayCommands.py",
          Commands.__file__)

    for name in MOVED_S43:
        check("r18s43_identity_" + name,
              getattr(Cmd, name) is getattr(Commands, name))

    check("r18s43_all_moved_names_identity",
          len(MOVED_S43) == 20
          and all(getattr(Cmd, n) is getattr(Commands, n)
                  for n in MOVED_S43),
          "moved=%d" % len(MOVED_S43))

    check("r18s43_moved_defs_live_in_commands",
          all(getattr(Commands, n).__module__
              == "ModernDisplayCommands"
              for n in MOVED_S43))

    cmd_defs43 = _top_level_defs(Cmd.__file__)
    check("r18s43_cmd_source_has_no_moved_defs",
          not [n for n in MOVED_S43 if n in cmd_defs43],
          "leaked=%s" % [n for n in MOVED_S43
                         if n in cmd_defs43])

    with open(Commands.__file__, encoding="utf-8") as fh:
        commands_tree43 = _ast.parse(fh.read(),
                                     Commands.__file__)
    commands_imports43 = []
    for node in _ast.walk(commands_tree43):
        if isinstance(node, _ast.Import):
            commands_imports43 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            commands_imports43.append(node.module)
    check("r18s43_commands_exact_imports",
          "ModernDisplayCmd" not in commands_imports43
          and sorted(set(commands_imports43))
          == ["FreeCADGui", "ModernDisplayDeleteGuard",
              "ModernDisplayFirstRun", "ModernDisplayPacks",
              "ModernDisplayPalette",
              "ModernDisplaySelection",
              "ModernDisplayTaskStrip",
              "ModernDisplayTimeline", "PySide.QtWidgets"],
          "imports=%s" % sorted(set(commands_imports43)))

    ok, detail = _fresh_import_order_s43(
        "ModernDisplayCommands", "ModernDisplayCmd")
    check("r18s43_fresh_commands_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s43(
        "ModernDisplayCmd", "ModernDisplayCommands")
    # Cmd-first legitimately pulls Commands in through
    # the shim; only identity + clean exit required.
    check("r18s43_fresh_cmd_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)

    check("r18s43_globals_resolve_to_defining_modules",
          Commands._show_dialog.__globals__
          is Commands.__dict__
          and Commands._show_dialog.__defaults__ is None
          and Commands._show_dialog.__kwdefaults__ is None
          and all(getattr(Commands, n) is getattr(Packs, n)
                  for n in ("apply_pack",
                            "apply_alternative_nav",
                            "revert_to_stock",
                            "apply_ribbon_layout",
                            "revert_ribbon_layout",
                            "ribbon_available",
                            "apply_piemenu_presets",
                            "revert_piemenu_presets",
                            "piemenu_available",
                            "apply_searchbar_defaults",
                            "revert_searchbar_defaults",
                            "searchbar_available",
                            "warm_searchbar_cache"))
          and Commands._visible_refusal
          is DG._visible_refusal
          and Commands.selection_switching_enabled
          is Sel.selection_switching_enabled
          and Commands.set_selection_switching
          is Sel.set_selection_switching)

    _cmd_paths43 = [cls for _name43, _mod43, cls
                    in _Registry.registrations()
                    if _mod43 == "ModernDisplayCmd"
                    and cls in MOVED_S43]
    check("r18s43_registry_command_paths_resolve",
          len(_cmd_paths43) == 19
          and all(getattr(Cmd, n) is getattr(Commands, n)
                  for n in _cmd_paths43),
          "paths=%d" % len(_cmd_paths43))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Cmd path, slice-43
    # probe, fresh HOME: every class GetResources /
    # IsActive, _show_dialog headless no-op).
    check("r18s43_resources_and_isactive_agree",
          all(getattr(Cmd, n)().GetResources()
              == getattr(Commands, n)().GetResources()
              and getattr(Cmd, n)().IsActive()
              == getattr(Commands, n)().IsActive() is True
              and getattr(Cmd, n)().GetResources()
              .get("MenuText")
              for n in MOVED_S43 if n != "_show_dialog"))

    check("r18s43_cmd_shim_still_intact",
          "__getattr__" in cmd_defs43
          and "__dir__" in cmd_defs43
          and Cmd._DELETE_DIALOG is DG._DELETE_DIALOG
          and Cmd._SELECTION_OBSERVER
          is Sel._SELECTION_OBSERVER
          and "_DELETE_DIALOG" in dir(Cmd)
          and not hasattr(Commands, "PACK_NAME")
          and not hasattr(Commands, "install_delete_guard")
          and not hasattr(Commands, "classify_object"))

    # --- R-18 slice 44: rollback leaf + trio (final) ---
    # Import-home decision (deliberate, serial): trio
    # verbatim to GuidedCore; warn + scrub impl
    # verbatim to the new App+Events leaf
    # ModernDisplayRollback; GuidedCore imports warn
    # and delegates scrub, PanelBase delegates scrub,
    # both call-time lookups on the defining leaf.
    # No rebound state, no monkeypatch writers.
    import ModernDisplayRollback as Rollback
    import ModernDisplayPanelBase as PanelBase44
    import ModernDisplayEvents as Events44

    check("r18s44_rollback_module_imports",
          Rollback.__name__ == "ModernDisplayRollback"
          and _os.path.basename(Rollback.__file__)
          == "ModernDisplayRollback.py",
          Rollback.__file__)

    for name in MOVED_S44:
        check("r18s44_identity_" + name,
              getattr(Guided, name) is getattr(Core, name))

    check("r18s44_all_moved_names_identity",
          len(MOVED_S44) == 5
          and all(getattr(Guided, n) is getattr(Core, n)
                  for n in MOVED_S44),
          "moved=%d" % len(MOVED_S44))

    check("r18s44_moved_defs_live_in_new_homes",
          Core.fillet_removed_volume.__module__
          == "ModernDisplayGuidedCore"
          and Core.chamfer_removed_volume.__module__
          == "ModernDisplayGuidedCore"
          and Core.shell_removed_volume.__module__
          == "ModernDisplayGuidedCore"
          and Core._scrub_rollback_or_warn.__module__
          == "ModernDisplayGuidedCore"
          and Rollback._warn_dangerous_swallow.__module__
          == "ModernDisplayRollback"
          and Rollback.scrub_rollback_or_warn.__module__
          == "ModernDisplayRollback"
          and PanelBase44.scrub_rollback_or_warn.__module__
          == "ModernDisplayPanelBase")

    guided_defs44 = _top_level_defs(Guided.__file__)
    check("r18s44_guided_source_has_no_moved_defs",
          not [n for n in MOVED_S44 if n in guided_defs44],
          "leaked=%s" % [n for n in MOVED_S44
                         if n in guided_defs44])

    with open(PanelBase44.__file__, encoding="utf-8") as fh:
        panel_src44 = fh.read()
    with open(Rollback.__file__, encoding="utf-8") as fh:
        rollback_src44 = fh.read()
    check("r18s44_panelbase_delegate_source",
          "scrub_rollback_or_warn"
          in _top_level_defs(PanelBase44.__file__)
          and "return _Rollback.scrub_rollback_or_warn(doc, obj)"
          in panel_src44
          and "_Events.scrub_rollback" not in panel_src44
          and "_Events.scrub_rollback(doc, obj)"
          in rollback_src44)

    rollback_tree44 = _ast.parse(rollback_src44,
                                 Rollback.__file__)
    rollback_imports44 = []
    for node in _ast.walk(rollback_tree44):
        if isinstance(node, _ast.Import):
            rollback_imports44 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            rollback_imports44.append(node.module)
    check("r18s44_rollback_exact_imports",
          sorted(set(rollback_imports44))
          == ["FreeCAD", "ModernDisplayEvents"],
          "imports=%s" % sorted(set(rollback_imports44)))

    with open(Core.__file__, encoding="utf-8") as fh:
        core_tree44 = _ast.parse(fh.read(), Core.__file__)
    core_imports44 = []
    for node in _ast.walk(core_tree44):
        if isinstance(node, _ast.Import):
            core_imports44 += [a.name for a in node.names]
        elif isinstance(node, _ast.ImportFrom) and node.module:
            core_imports44.append(node.module)
    check("r18s44_guidedcore_exact_imports",
          "ModernDisplayGuided" not in core_imports44
          and "ModernDisplaySketch" not in core_imports44
          and "ModernDisplaySketchCore" not in core_imports44
          and "ModernDisplayPanelBase" not in core_imports44
          and "SketcherGui" not in core_imports44
          and "FreeCADGui" not in core_imports44
          and sorted(set(core_imports44))
          == ["BOPTools", "FreeCAD",
              "ModernDisplayParameters",
              "ModernDisplayRollback", "Part",
              "Sketcher", "json", "math"],
          "imports=%s" % sorted(set(core_imports44)))

    ok, detail = _fresh_import_order_s44(
        "ModernDisplayGuidedCore", "ModernDisplayGuided")
    check("r18s44_fresh_guidedcore_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s44(
        "ModernDisplayGuided", "ModernDisplayGuidedCore")
    # Guided-first legitimately pulls GuidedCore and
    # the leaf in through the shim; only identity +
    # clean exit required.
    check("r18s44_fresh_guided_first_identity",
          "identity=True" in detail and "rc=0" in detail, detail)
    ok, detail = _fresh_import_order_s44(
        "ModernDisplayRollback", "ModernDisplayGuidedCore")
    check("r18s44_fresh_rollback_first_no_cycle", ok, detail)
    ok, detail = _fresh_import_order_s44(
        "ModernDisplayPanelBase", "ModernDisplayGuidedCore")
    check("r18s44_fresh_panelbase_first_no_cycle", ok, detail)

    check("r18s44_globals_and_defaults",
          all(getattr(Core, n).__globals__ is Core.__dict__
              for n in ("fillet_removed_volume",
                        "chamfer_removed_volume",
                        "shell_removed_volume",
                        "_scrub_rollback_or_warn"))
          and Core._warn_dangerous_swallow
          is Rollback._warn_dangerous_swallow
          and Core._Rollback is Rollback
          and PanelBase44._Rollback is Rollback
          and Rollback._Events is Events44
          and Core.fillet_removed_volume.__defaults__ == (None,)
          and Core.chamfer_removed_volume.__defaults__
          == (None, "Equal distance", 0.0, 45.0, False)
          and Core.shell_removed_volume.__defaults__
          == (None, "Inside", None)
          and Core._warn_dangerous_swallow.__defaults__ is None
          and Core._scrub_rollback_or_warn.__defaults__ is None
          and Rollback.scrub_rollback_or_warn.__defaults__
          is None)

    check("r18s44_staying_code_stayed_in_guided",
          Guided.edit_snapshot_for_feature.__module__
          == "ModernDisplayGuided"
          and Guided.guided_edit_fallback_reason.__module__
          == "ModernDisplayGuided"
          and Guided._announce_guided_edit_fallback.__module__
          == "ModernDisplayGuided"
          and Guided._edit_snapshot_dict.__module__
          == "ModernDisplayGuided"
          and Guided.create_sketch.__module__
          == "ModernDisplayGuided"
          and Guided.route_click_to_sketch_region.__module__
          == "ModernDisplayGuided"
          and Guided.active_body.__module__
          == "ModernDisplayGuided"
          and Guided.ensure_body.__module__
          == "ModernDisplayGuided"
          and isinstance(Guided.LAST_GUIDED_EDIT_FALLBACK, dict)
          and not hasattr(Core, "edit_snapshot_for_feature")
          and not hasattr(Core, "guided_edit_fallback_reason")
          and not hasattr(Core, "create_sketch")
          and not hasattr(Core, "route_click_to_sketch_region")
          and not hasattr(Core, "active_body")
          and not hasattr(Rollback, "fillet_removed_volume"))

    # Behaviour agree on both paths (values first
    # pinned pre-move through the Guided path,
    # slice-44 probe, fresh HOME: fillet Edge1 r1
    # 2.146018366025487, chamfer Edge1 s1 5.0, shell
    # Face6 t1 576.0 on the 10 mm cube, scratch
    # features cleaned, rollback set empty).
    import Part as _Part44
    _doc44 = App.newDocument("r18s44")
    try:
        _body44 = _doc44.addObject("PartDesign::Body", "Body")
        _sk44 = _body44.newObject(
            "Sketcher::SketchObject", "Sketch")
        _pts44 = [(0, 0), (10, 0), (10, 10), (0, 10)]
        for _i44 in range(4):
            _a44 = _pts44[_i44]
            _b44 = _pts44[(_i44 + 1) % 4]
            _sk44.addGeometry(_Part44.LineSegment(
                App.Vector(_a44[0], _a44[1], 0),
                App.Vector(_b44[0], _b44[1], 0)), False)
        _doc44.recompute()
        _pad44 = _body44.newObject("PartDesign::Pad", "Pad")
        _pad44.Profile = _sk44
        _pad44.Length = 10.0
        _doc44.recompute()

        def _excluded44():
            return sorted(
                o.Name for o in list(_doc44.RollbackExcluded)
                if o is not None)

        def _scratch44():
            return sorted(o.Name for o in _doc44.Objects
                          if "Scratch" in o.Name)

        check("r18s44_trio_values_agree",
              abs(Guided.fillet_removed_volume(
                  _body44, _pad44, ["Edge1"], 1.0)
                  - 2.146018366025487) < 1e-9
              and abs(Core.fillet_removed_volume(
                  _body44, _pad44, ["Edge1"], 1.0)
                  - 2.146018366025487) < 1e-9
              and Guided.chamfer_removed_volume(
                  _body44, _pad44, ["Edge1"], 1.0) == 5.0
              and Core.chamfer_removed_volume(
                  _body44, _pad44, ["Edge1"], 1.0) == 5.0
              and Guided.shell_removed_volume(
                  _body44, _pad44, ["Face6"], 1.0) == 576.0
              and Core.shell_removed_volume(
                  _body44, _pad44, ["Face6"], 1.0) == 576.0
              and Guided.fillet_removed_volume(
                  _body44, None, ["Edge1"], 1.0) is None
              and Core.chamfer_removed_volume(
                  _body44, _pad44, [], 1.0) is None
              and Guided.shell_removed_volume(
                  _body44, _pad44, ["Face6"], 6.0) is None
              and _scratch44() == []
              and _excluded44() == []
              and _body44.Tip.Name == "Pad",
              "scratch=%s excluded=%s"
              % (_scratch44(), _excluded44()))

        _tmp44 = _doc44.addObject("PartDesign::Plane", "Tmp44")
        _doc44.removeObject(_tmp44.Name)
        _doc44.recompute()
        _scrub_ok44 = (
            Guided._scrub_rollback_or_warn(None, None) is True
            and Core._scrub_rollback_or_warn(
                _doc44, _tmp44) is True)
        for _fn44 in (Guided._scrub_rollback_or_warn,
                      Core._scrub_rollback_or_warn,
                      PanelBase44.scrub_rollback_or_warn,
                      Rollback.scrub_rollback_or_warn):
            _doc44.RollbackExcluded = [_pad44]
            _scrub_ok44 = (_scrub_ok44
                           and _excluded44() == ["Pad"]
                           and _fn44(_doc44, _pad44) is True
                           and _excluded44() == [])
        check("r18s44_scrub_semantics_agree", _scrub_ok44,
              "excluded=%s" % _excluded44())

        class _FakePanel44(object):
            pass

        _fake44 = _FakePanel44()
        _fake44.doc = _doc44
        _doc44.RollbackExcluded = [_pad44]
        check("r18s44_panelbase_method_scrub_agree",
              PanelBase44.GuidedTaskPanelBase._scrub_rollback(
                  _fake44, _pad44) is True
              and _excluded44() == [])

        check("r18s44_warn_agree",
              Guided._warn_dangerous_swallow(
                  "probe44", RuntimeError("x")) is None
              and Core._warn_dangerous_swallow(
                  "probe44", RuntimeError("x")) is None
              and Rollback._warn_dangerous_swallow(
                  "probe44", RuntimeError("x")) is None)

        # Live delegation: patching the defining leaf
        # is honoured by both delegates and by the
        # trio (scrub False = scratch feature stays,
        # R-7 fail-closed), then restore and clean up.
        _orig_scrub44 = Rollback.scrub_rollback_or_warn
        try:
            Rollback.scrub_rollback_or_warn = (
                lambda doc, obj: False)
            _live44 = (
                PanelBase44.scrub_rollback_or_warn(
                    _doc44, _pad44) is False
                and Core._scrub_rollback_or_warn(
                    _doc44, _pad44) is False
                and Guided._scrub_rollback_or_warn(
                    _doc44, _pad44) is False
                and abs(Core.fillet_removed_volume(
                    _body44, _pad44, ["Edge1"], 1.0)
                    - 2.146018366025487) < 1e-9
                and _scratch44() == ["FilletScratch"])
        finally:
            Rollback.scrub_rollback_or_warn = _orig_scrub44
        _left44 = _doc44.getObject("FilletScratch")
        if _left44 is not None:
            _live44 = (_live44
                       and Guided._scrub_rollback_or_warn(
                           _doc44, _left44) is True)
            _doc44.removeObject(_left44.Name)
            _doc44.recompute()
        check("r18s44_live_delegation_leaf_patch",
              _live44 and _scratch44() == []
              and _excluded44() == [],
              "scratch=%s excluded=%s"
              % (_scratch44(), _excluded44()))

        # Fail-closed through the events service: a
        # failing registered scrub hook makes the leaf
        # return False and leaves the object in the
        # rollback set (caller must not delete); the
        # restored hook scrubs it provably out.
        _orig_hook44 = Events44.get_hook("scrub_rollback")

        def _boom44(doc, obj):
            raise RuntimeError("r18s44 injected scrub failure")

        _fail44 = _orig_hook44 is not None
        try:
            Events44.register_hook("scrub_rollback", _boom44)
            _doc44.RollbackExcluded = [_pad44]
            _fail44 = (_fail44
                       and Rollback.scrub_rollback_or_warn(
                           _doc44, _pad44) is False
                       and _excluded44() == ["Pad"]
                       and PanelBase44.scrub_rollback_or_warn(
                           _doc44, _pad44) is False
                       and _excluded44() == ["Pad"])
        finally:
            if _orig_hook44 is not None:
                Events44.register_hook(
                    "scrub_rollback", _orig_hook44)
        _fail44 = (_fail44
                   and Guided._scrub_rollback_or_warn(
                       _doc44, _pad44) is True
                   and _excluded44() == [])
        check("r18s44_scrub_failure_blocks_delete", _fail44,
              "hook=%r excluded=%s"
              % (_orig_hook44, _excluded44()))
    finally:
        try:
            App.closeDocument(_doc44.Name)
        except Exception:
            pass

except Exception as exc:
    import traceback
    traceback.print_exc()
    check("r18_gate_exception", False, repr(exc))
_rec.end_gate("gate_r18")
_rec.finish()
