# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay timeline strip — piece (b) of the Modern display layer.

A thin bottom strip over a PartDesign Body's feature list (plan §3(b),
D2).  Gui-layer Python + data only: it reads ``body.Group`` + ``body.Tip``
and writes ONLY the ``Tip`` property and the ``Suppressed`` flag — the
same assignments the built-in ``PartDesign_MoveTip`` command and the
suppress toggle already make.  No App changes, no C++, no new hard
dependency (Ribbon / PieMenu / SearchBar are irrelevant here; the strip
works with stock toolbars).

Honest limits, measured by experiments E1–E3 (see
``EXPERIMENTS-E1-E3.md``) — the strip NEVER claims otherwise:

* Tip scrub is DISPLAY-LEVEL rollback only: ``Body.Shape`` becomes the
  Tip feature's shape, but recompute does NOT stop at the Tip (E1:
  Tip-at-Pad 1.102 s vs full-Tip 1.112 s, ratio 0.99).  No recompute
  saving is promised or attempted here; a Tip-aware recompute / Freeze
  strategy is a separate scoped item.
* (Timeline rollback Piece 1, 2026-11-30: the E1 limit above is GONE
  for ``set_tip()`` — it now does a bounded recompute of the pre-Tip
  objects only, then ``body.recompute()`` to refresh ``Body.Shape``.
  D1/D2/D3 gated on the piece-0 corpus; see
  ``code-study/Timeline-Piece1-Results.md``.  What remains cooperative,
  not enforced: a stray full ``doc.recompute()`` from any OTHER caller
  still executes post-Tip features (D6 — pieces 4–5 close it).)
* (Timeline rollback Piece 2, 2026-11-30: edit-at-rollback semantics.
  ``edit_feature_property()`` is the strip's edit entry point: a
  pre-Tip (or Tip) property edit recomputes bounded to the Tip; a
  post-Tip property edit rolls the Tip forward to that feature first,
  in the SAME transaction, then recomputes bounded to the new Tip —
  the edited feature is never silently executed while the Tip stays
  behind it.  ``insert_after_tip()`` gates (not rebuilds) insert-while-
  rolled-back: the core already moves the Tip and rewires BaseFeature
  both ways; the strip verifies that and does the bounded recompute.
  Edits made OUTSIDE the strip (property editor, tree) close their own
  transaction before any poll sees them, so "same transaction" is not
  literally achievable there — the 500 ms poll instead catches them on
  the next tick via ``poll_correct()``: a changed pre-Tip property gets
  a loud bounded recompute; a changed post-Tip property gets a loud
  Tip-forward + bounded recompute.  The correction is visible
  (console warning + LAST_POLL_CORRECTION) and never silent.  D4 gated
  on the piece-0 corpus (TL-06 for all edit sequences); see
  ``code-study/Timeline-Piece2-Results.md``.)
* (Timeline rollback Piece 3, 2026-11-30: save / reload persistence.
  Opening a rolled-back document does NOT recompute post-Tip features,
  but their Touched flags do not reliably survive save/reload — a file
  saved after a full recompute reopens with post-Tip features
  Up-to-date and stale shapes, so a later full recompute does nothing
  (count 0) and a forward scrub just copies the stale Tip shape
  (piece 0 §4).  ``rederive_pending_state()`` re-derives the pending
  state from the Tip on open: every post-Tip solid ends up Touched
  with its stale shape intact, Body.Shape is the Tip shape, and NO
  post-Tip feature executes during the re-derivation.  It is
  idempotent and a no-op when the Tip is at the end.  The strip's
  500 ms poll runs it (``rederive_pending_state_if_needed()``) on
  first sight of a Body and whenever the flags are missing, and
  ``repair_stale_body_shape()`` re-applies the bounded recompute when
  an undo/redo of a Tip move leaves Body.Shape stale (D8 undo/redo
  half).  D5 gated on the piece-0 corpus; see
  ``code-study/Timeline-Piece3-Results.md``.)
* (Timeline rollback Piece 4, 2026-11-30: Approach B, per-call
  exclusion set in C++ — ``Document::recompute(objs, force,
  checkCycle, exclude)``.  The strip's bounded call now passes the
  post-Tip solids as ``exclude``: the exclusion is enforced INSIDE
  the topo walk, so a post-Tip solid is skipped even if listed
  explicitly or pulled in through a dependency closure, and its
  dependents are skipped too (the existing error-filter path
  pattern).  The Group-closure trap is fixed inside the walk — Body
  CAN be in the list with exclusions — proven by the
  ``strip_d4_closure`` corpus scenario; the strip itself keeps Body
  out of the list so the D1–D3 counts stay exactly comparable to
  pieces 1–3.  What remains cooperative, not enforced: a stray full
  ``doc.recompute()`` from any OTHER caller that passes NO exclusion
  set still executes post-Tip features (D6 — piece 5 closes it).)
* (Timeline rollback Piece 5, 2026-11-30: Approach C, persistent
  rollback state — ``Document.RollbackExcluded``, a hidden generic
  ``PropertyLinkList`` on the Document (App owns the storage, the
  strip decides membership from the Tip; App never learns what a
  Tip is).  ``Document::recompute`` consults it on EVERY call,
  unioned with the per-call exclusion set from piece 4, so a stray
  full ``doc.recompute()`` while rolled back executes 0 post-Tip
  features (D6 in full).  ``set_tip()`` maintains it from the Tip
  in the same transaction as the Tip move; the set is re-derived
  from the Tip on document open (``rederive_pending_state``
  reconciles first) and after undo/redo (the poll reconciles on
  every tick — needed because a Document's own properties are NOT
  transaction participants, so undo restores the Tip but not the
  set, measured piece 5 probe P5-1).  A stale set therefore never
  survives a re-derive, a repair, or one poll tick.  D5/D6/D7
  gated on the piece-0 corpus; see
  ``code-study/Timeline-Piece5-Results.md``.)
* Suppress is a row action on plain features and on the Tip feature
  itself — but suppressing a feature that is the ORIGINAL of a
  ``FeatureTransformed`` (pattern / mirror / multi-transform) is a
  SILENT NO-OP in the core (E3b: ``Transformed::execute`` early-returns
  without updating ``Shape``).  The strip therefore DISABLES suppress
  on patterned originals and shows the reason; ``toggle_suppress()``
  refuses them with a ``RuntimeError`` instead of pretending it worked.
* No ``SuppressedShape`` face display is promised (E3 measured 0 faces
  / null for a suppressed Pocket).
* The dock panel is a runtime-added ``QDockWidget``: Qt ``saveState``
  does NOT resurrect it after a restart (E2), so the workbench
  re-creates and places it on EVERY activation (``ensure_timeline_dock``
  is called from ``InitGui.Initialize`` and from the menu command).
  Hiding ComboView (``Std_ComboView`` / the "Model" dock) IS persistent
  (E2), but the strip ships at the BOTTOM (Modern placement) with
  ComboView left alone by default; hiding it is a separate menu
  command, not the default.

Docking note (E2): ``Gui`` exposes no ``addDockWindow`` /
``DockWindowManager`` Python attribute, so the strip uses plain-Qt
``QMainWindow.addDockWidget(Qt.BottomDockWidgetArea, dock)``.

UI-11 assembly grouping: while the modern chrome and its
assembly-chrome switch are on and an assembly is active,
the strip groups that assembly's steps instead -- its
components first, then its relationships (joints), each
group labelled.  Clicking a step selects it; double-click
edits a joint or makes a component active.  There is no
assembly rollback, so the slider and the body-feature
buttons are disabled with the reason said in plain words.
Switch or chrome off, or no active assembly, is the body
timeline exactly as before.
"""

import FreeCAD as App

STRIP_DOCK_OBJECT_NAME = "ModernTimeline"
STRIP_DOCK_TITLE = "Modern Timeline"

# ---------------------------------------------------------------------------
# Pure logic (no Gui import: usable from FreeCADCmd for unit checks)
# ---------------------------------------------------------------------------


def _is_solid_feature(obj):
    try:
        return obj.isDerivedFrom("PartDesign::Feature")
    except Exception:
        try:
            return obj.TypeId.startswith("PartDesign::")
        except Exception:
            return False


def parent_body(feature):
    """The PartDesign Body owning ``feature``, or None.  (1.1.4 Python
    has no ``getParentBody`` on PartDesign::Feature; the GeoFeatureGroup
    parent is the Body.)"""
    if feature is None:
        return None
    try:
        parent = feature.getParentGeoFeatureGroup()
        if parent is not None and _is_body(parent):
            return parent
    except Exception:
        pass
    try:
        for obj in feature.Document.Objects:
            if _is_body(obj) and feature in list(obj.Group):
                return obj
    except Exception:
        pass
    return None


def active_body(doc=None):
    """The Body the strip shows: the Body owning the current selection,
    else the first PartDesign::Body in the document, else None."""
    doc = doc or App.ActiveDocument
    if doc is None:
        return None
    try:
        import FreeCADGui as Gui

        sel = Gui.Selection.getSelection()
        for obj in sel:
            if obj is not None and _is_body(obj):
                return obj
            body = parent_body(obj)
            if body is not None:
                return body
    except Exception:
        pass
    for obj in doc.Objects:
        if _is_body(obj):
            return obj
    return None


def _is_body(obj):
    try:
        return obj.isDerivedFrom("PartDesign::Body")
    except Exception:
        try:
            return obj.TypeId == "PartDesign::Body"
        except Exception:
            return False


def body_features(body):
    """Ordered solid-feature history of a Body: ``body.Group`` in order,
    restricted to PartDesign features (sketches / datums are not Tip
    targets and are not listed)."""
    if body is None:
        return []
    try:
        group = list(body.Group)
    except Exception:
        return []
    return [obj for obj in group if _is_solid_feature(obj)]


def _same_feature(a, b):
    """Same document object?  Compare by Name, NOT by ``is``: FreeCAD
    hands out a fresh Python wrapper per access after a recompute, so
    wrapper identity is unreliable (proved live: after a suppress +
    recompute the Tip row was never matched and the strip lost its
    current item)."""
    if a is None or b is None:
        return False
    try:
        return a.Name == b.Name
    except Exception:
        return a is b


def tip_index(body):
    """Index of ``body.Tip`` in ``body_features(body)``, or -1."""
    features = body_features(body)
    try:
        tip = body.Tip
    except Exception:
        return -1
    for i, feat in enumerate(features):
        if _same_feature(feat, tip):
            return i
    return -1


def pending_row_names(body):
    """Names of the solid features the strip marks pending (piece 6,
    D8): the post-Tip solids in ``body_features()`` order. A row is
    pending by POSITION (after the Tip), not by the transient Touched
    flag — the flag is lost across undo/reload until the poll
    re-derives it, but the rollback state itself IS the Tip position.
    Pure logic, no Qt — headless-testable."""
    idx = tip_index(body)
    if idx < 0:
        return []
    return [f.Name for f in body_features(body)[idx + 1:]]


def rollback_indicator(body):
    """Rollback banner state for the strip (piece 6, D8). Returns
    ``(is_rolled_back, text, pending_count)``. Rolled back = Tip
    exists and is not the last solid feature; the banner names the
    Tip and counts the pending features. Pure logic, no Qt —
    headless-testable. ``body`` must have features (the strip keeps
    its own No Body / no-features labels for the empty cases)."""
    features = body_features(body)
    idx = tip_index(body)
    if idx < 0:
        return (False, "Current feature: none", 0)
    pending = len(features) - idx - 1
    if pending == 0:
        return (False, "Current feature: %s" % features[idx].Label, 0)
    return (True,
            "Rolled back \u00b7 current feature: %s \u00b7 "
            "%d later feature(s) not applied"
            % (features[idx].Label, pending),
            pending)


def pre_tip_objects(body, tip=None):
    """``body.Group`` objects up to and including ``tip`` (default
    ``body.Tip``), in order — sketches/datums included by POSITION, not
    by type: a sketch for a pre-Tip feature sits before it in the
    Group and belongs in the bounded recompute.  (Timeline rollback
    Piece 1, Approach A.)  Raises ``RuntimeError`` if ``tip`` is not
    in the Group — a Tip outside its own Body's history is a loud
    failure, never a silent empty bound."""
    if body is None:
        return []
    if tip is None:
        try:
            tip = body.Tip
        except Exception:
            return []
        if tip is None:
            return []
    out = []
    for obj in list(body.Group):
        out.append(obj)
        if _same_feature(obj, tip):
            return out
    raise RuntimeError(
        "Tip %s is not in Body %s Group" % (tip.Name, body.Name)
    )


def post_tip_objects(body, tip=None):
    """``body.Group`` objects AFTER ``tip`` (default ``body.Tip``), in
    order.  ``tip=None`` means everything is post-Tip.  Raises
    ``RuntimeError`` if ``tip`` is not in the Group (same rule as
    ``pre_tip_objects``)."""
    if body is None:
        return []
    group = list(body.Group)
    if tip is None:
        try:
            tip = body.Tip
        except Exception:
            return group
        if tip is None:
            return group
    for i, obj in enumerate(group):
        if _same_feature(obj, tip):
            return group[i + 1:]
    raise RuntimeError(
        "Tip %s is not in Body %s Group" % (tip.Name, body.Name)
    )


def patterned_original_names(doc):
    """Names of features that are the original of a FeatureTransformed
    (LinearPattern / PolarPattern / Mirrored / MultiTransform) in the
    document.  Suppressing any of these is a silent no-op (E3b)."""
    blocked = set()
    if doc is None:
        return blocked
    for obj in doc.Objects:
        try:
            if not obj.isDerivedFrom("PartDesign::Transformed"):
                continue
        except Exception:
            continue
        try:
            originals = list(obj.Originals)
        except Exception:
            continue
        for orig in originals:
            try:
                blocked.add(orig.Name)
            except Exception:
                pass
    return blocked


def suppress_blocked_reason(feature, doc=None):
    """Reason suppress must be disabled for this feature, or None if
    suppress is allowed.  (E3b: patterned originals only.)"""
    if feature is None:
        return "no feature selected"
    doc = doc or feature.Document
    if feature.Name in patterned_original_names(doc):
        return (
            "Suppress is not applicable to this feature: it is "
            "the original of a pattern or mirror, so suppressing "
            "it would leave every copy unchanged."
        )
    return None


def feature_error(feature):
    """True if the feature is in an error state (for the row marker)."""
    try:
        state = list(feature.State)
    except Exception:
        return False
    return ("Invalid" in state) or ("Error" in state)


# Diagnostics of the last set_tip() call (count = objects actually
# recomputed by the bounded call; pre/post-tip object names; Body
# volume after the refresh).  The return value stays the Body volume
# (unchanged public contract); tests read the count here.
LAST_SET_TIP = {}


def _bounded_recompute(body, tip_feature):
    """Bounded recompute up to ``tip_feature`` (Approach A, piece 1):
    ``doc.recompute(pre_tip_objects)`` — ``Body`` deliberately NOT in
    the list (its ``Group`` link would pull the whole chain into the
    dependency closure, survey exp2/exp4) — then ``body.recompute()``
    to refresh ``Body.Shape`` from the Tip shape.  (Piece 4,
    Approach B: the bounded call now also passes the post-Tip solids
    as a per-call exclusion set — ``doc.recompute(pre_tip, False,
    False, post_solids)`` — so the bound is ENFORCED inside the topo
    walk: an explicitly listed or closure-pulled post-Tip solid is
    skipped, not executed, and its dependents are skipped too.  Body
    stays out of the list so the D1–D3 counts stay exactly
    comparable to pieces 1–3; the Body-in-list closure fix is gated
    by the strip_d4_closure corpus scenario.)  Post-Tip solids are
    marked pending (``enforceRecompute``) FIRST, and the loud-failure
    probe from ``set_tip()`` runs here: any post-Tip solid whose
    ``Touched`` flag cleared, or whose volume moved, means a pre-Tip
    dependency closure pulled it in.  Returns a dict with ``count``,
    ``body_volume``, ``executed`` (names), ``changed_vol`` (names),
    ``pre_tip`` / ``post_tip`` (names).  Callers raise on a non-empty
    probe — never a silent pass.  ``tip_feature=None`` means an empty
    pre-Tip list: the document recompute is SKIPPED entirely
    (``doc.recompute([])`` means "recompute everything")."""
    doc = body.Document
    if tip_feature is None:
        pre_tip = []
        post_tip = list(body.Group)
    else:
        pre_tip = pre_tip_objects(body, tip_feature)
        post_tip = post_tip_objects(body, tip_feature)
    # Snapshot post-Tip SOLID volumes for the loud-failure probe (a
    # post-Tip feature that executes with unchanged inputs keeps its
    # volume, so the Touched flag below is the real probe; the volume
    # check is belt-and-braces).  Only solids are enforced/probed:
    # post-Tip sketches/datums are Tip-independent geometry — their
    # shapes do not go stale on rollback, so marking them pending
    # would make a forward scrub re-execute them for nothing (measured
    # during development of piece 1: enforcing them inflated the D2
    # count 2 -> 3 with a sketch re-execution).
    post_solids = [o for o in post_tip if _is_solid_feature(o)]
    post_vol = {}
    for obj in post_solids:
        try:
            post_vol[obj.Name] = float(obj.Shape.Volume)
        except Exception:
            post_vol[obj.Name] = None
    # Mark post-Tip solids pending FIRST: the bounded call must leave
    # every one of them Touched (see the probe below).  This is the
    # honest in-session state of a rollback — the features are pending,
    # not current — and it makes "not executed" checkable for every
    # post-Tip solid, not just the Tip's direct dependent (Touched
    # propagates only one level per recompute, piece-0 §5).
    for obj in post_solids:
        try:
            obj.enforceRecompute()
        except Exception:
            pass
    count = 0
    if pre_tip:
        # Piece 4 (Approach B): the bounded call carries the post-Tip
        # solids as a per-call exclusion set.  The exclusion is
        # enforced INSIDE the topo walk, so a post-Tip solid is
        # skipped even if it is listed explicitly or pulled in
        # through a dependency closure (e.g. via Body's Group link):
        # it stays Touched with its stale shape, and its dependents
        # are skipped too.  Body itself is still NOT in the list
        # (its refresh stays the separate body.recompute() below),
        # so the D1-D3 counts stay exactly comparable to pieces
        # 1-3; the Body-in-list closure fix is gated by the
        # strip_d4_closure corpus scenario, not by this call.
        count = doc.recompute(pre_tip, False, False, post_solids)
    # Refresh Body.Shape from the (now current) Tip shape.  This is a
    # single-object recompute: it touches no post-Tip feature.
    body.recompute()
    # LOUD-FAILURE PROBE: no post-Tip solid may have executed.  An
    # executed solid ends NOT Touched — nothing re-touches a solid
    # after its own execution in topo order (re-touching flows
    # base -> dependent, i.e. forward, and the solid's own execution
    # is the last thing that happens to it).  A post-Tip solid that
    # executed via a cross-link therefore shows up here.
    executed = []
    for obj in post_solids:
        try:
            still_touched = "Touched" in list(obj.State)
        except Exception:
            still_touched = False
        if not still_touched:
            executed.append(obj.Name)
    changed_vol = []
    for obj in post_solids:
        try:
            now = float(obj.Shape.Volume)
        except Exception:
            now = None
        if post_vol.get(obj.Name) is not None and now is not None \
                and abs(now - post_vol[obj.Name]) > 0.05:
            changed_vol.append(obj.Name)
    try:
        body_vol = float(body.Shape.Volume)
    except Exception:
        body_vol = None
    return {
        "count": count,
        "body_volume": body_vol,
        "executed": executed,
        "changed_vol": changed_vol,
        "pre_tip": [o.Name for o in pre_tip],
        "post_tip": [o.Name for o in post_tip],
    }


def _bounded_recompute_or_raise(body, tip_feature, what):
    """``_bounded_recompute`` + the loud failure: raise RuntimeError
    naming the executed post-Tip objects instead of returning a
    silently-wrong model.  Returns the result dict on success."""
    res = _bounded_recompute(body, tip_feature)
    if res["executed"] or res["changed_vol"]:
        raise RuntimeError(
            "Timeline rollback FAILED during %s: post-Tip object(s) "
            "executed during the bounded recompute (touched-flag "
            "cleared: %s; volume changed: %s) — a pre-Tip dependency "
            "closure pulled a post-Tip feature in"
            % (what, res["executed"], res["changed_vol"])
        )
    return res


def set_tip(body, feature):
    """Move the Tip to ``feature`` (or None for no tip): the same
    assignment ``PartDesign_MoveTip`` makes (``Tip = <feature>``), in a
    normal transaction so undo/redo work.  Visibility follows MoveTip:
    only the Tip feature is shown; features after it are hidden.
    Returns the new Body.Shape volume (or None if unreadable).

    Timeline rollback Piece 1 (Approach A — bounded recompute): the
    recompute is bounded to the pre-Tip objects — ``body.Group`` up to
    and including the Tip, in order (sketches/datums by position) —
    then ``body.recompute()`` refreshes ``Body.Shape`` from the Tip
    shape.  ``Body`` itself is deliberately NOT in the recompute list:
    its ``Group`` link would pull the whole chain into the dependency
    closure (survey exp2/exp4).  Post-Tip solid features are marked
    pending (``enforceRecompute``) BEFORE the bounded call, so they are
    provably unexecuted afterwards: any post-Tip solid whose
    ``Touched`` flag cleared, or whose volume moved, means a pre-Tip
    object's dependency closure pulled it in — a LOUD ``RuntimeError``,
    never a silent pass.  (Post-Tip sketches/datums are NOT marked
    pending: their geometry is Tip-independent.)  (Piece 4: within
    THIS call the bound is now enforced by the exclusion set — a
    post-Tip solid listed explicitly or pulled in by a closure is
    skipped, not executed.  A stray full ``doc.recompute()`` from any
    other caller that passes NO exclusion set still executes post-Tip
    features: cooperative, not enforced — D6, piece 5.)
    NOTE: ``doc.recompute([])`` means "recompute everything", so an
    empty pre-Tip list (Tip=None) SKIPS the document recompute
    entirely instead of passing an empty list."""
    if body is None:
        raise RuntimeError("no Body to set the tip on")
    doc = body.Document
    # Validate + split BEFORE touching anything: a Tip outside the
    # Body's Group raises here, with the document untouched.
    if feature is None:
        pre_tip = []
        post_tip = list(body.Group)
    else:
        pre_tip = pre_tip_objects(body, feature)
        post_tip = post_tip_objects(body, feature)
    # Snapshot post-Tip SOLID volumes for the loud-failure probe (a
    # post-Tip feature that executes with unchanged inputs keeps its
    # volume, so the Touched flag below is the real probe; the volume
    # check is belt-and-braces).  Only solids are enforced/probed:
    # post-Tip sketches/datums are Tip-independent geometry — their
    # shapes do not go stale on rollback, so marking them pending
    # would make a forward scrub re-execute them for nothing (measured
    # during development: enforcing them inflated the D2 count 2 -> 3
    # with a sketch re-execution).
    post_solids = [o for o in post_tip if _is_solid_feature(o)]
    post_vol = {}
    for obj in post_solids:
        try:
            post_vol[obj.Name] = float(obj.Shape.Volume)
        except Exception:
            post_vol[obj.Name] = None
    doc.openTransaction("Set Tip")
    try:
        body.Tip = feature
        # Piece 5 (Approach C): the persistent exclusion set is
        # maintained from the Tip in the SAME transaction as the Tip
        # move, before any recompute runs — moving the Tip forward
        # clears the entries, moving it back repopulates them. (One
        # honesty note: a Document's own properties are NOT
        # transaction participants — probe P5-1 — so undo restores
        # the Tip but not the set; the poll's reconcile repairs that
        # on the next tick, and rederive/repair reconcile first.)
        _write_rollback_excluded(doc, _post_tip_solids_for_doc(doc))
    finally:
        doc.commitTransaction()
    # Recompute AFTER the transaction commits: recomputing inside the
    # transaction muddies undo (the Tip assignment must be the whole
    # transacted change, as in PartDesign_MoveTip's openCommand).
    # The bounded recompute + loud-failure probe live in
    # _bounded_recompute (piece 2 refactor — same behaviour as piece 1).
    res = _bounded_recompute(body, feature)
    count = res["count"]
    body_vol = res["body_volume"]
    executed = res["executed"]
    changed_vol = res["changed_vol"]
    LAST_SET_TIP.clear()
    LAST_SET_TIP.update({
        "count": count,
        "pre_tip": res["pre_tip"],
        "post_tip": res["post_tip"],
        "body_volume": body_vol,
    })
    _apply_tip_visibility(body)
    # HX-1 (c): our own Tip move must not trip the poll — a
    # post-Tip feature the snapshot never saw (created since the
    # last seed, then rolled back past) otherwise read as an
    # out-of-strip edit and the poll rolled the Tip straight
    # back forward (measured live).
    seed_poll_snapshot(body)
    if executed or changed_vol:
        raise RuntimeError(
            "Timeline rollback FAILED: post-Tip object(s) executed "
            "during the bounded recompute (touched-flag cleared: %s; "
            "volume changed: %s) — a pre-Tip dependency closure pulled "
            "a post-Tip feature in" % (executed, changed_vol)
        )
    return body_vol


# ---------------------------------------------------------------------------
# Piece 2 — edit-at-rollback semantics
# ---------------------------------------------------------------------------

# Scalar property types snapshotted by the poll correction (see
# poll_correct): input values of a solid feature.  Links, Shape,
# Placement, Visibility and Suppressed are excluded by type or by
# name — they are either not input values or are handled elsewhere
# (Suppressed by toggle_suppress, Tip by set_tip).
_POLL_PROP_TYPES = (
    "App::PropertyLength", "App::PropertyAngle", "App::PropertyFloat",
    "App::PropertyInteger", "App::PropertyBool",
    "App::PropertyEnumeration", "App::PropertyString",
    "App::PropertyQuantity", "App::PropertyVector",
)
_POLL_PROP_EXCLUDE_NAMES = (
    "Shape", "Placement", "Visibility", "Suppressed", "Tip",
    "BaseFeature", "Profile", "Base",
    # HX-1 (c): derived/internal churn is not a user edit — a
    # label rename or an element-map version bump must not read
    # as an out-of-strip edit and trigger a correction.
    "Label", "Label2", "_ElementMapVersion",
)

# Diagnostics of the last strip edit / insert / poll correction.
LAST_EDIT = {}
LAST_INSERT = {}
LAST_POLL_CORRECTION = {}

# Last-seen per-solid property snapshot, keyed by id() of the live Body
# wrapper.  FreeCAD returns the SAME Python wrapper for the same
# underlying object within a process (proved live: ``b is
# doc.getObject("Body")``), so id() is stable across accesses — but a
# (doc Name, body Name) key is NOT: closing a document and reopening
# the same file reuses the Name, and a stale snapshot would then
# "correct" a change that never happened in the new document (caught
# by the piece-2 probe).  The record keeps the Body wrapper alive so
# its id cannot be reused while the entry exists, lookup verifies the
# stored Body IS the caller's Body (R-15), and entries are dropped
# when their document closes (the rollback-cache observer below,
# R-15) as well as pruned on every poll (_prune_poll_snapshots).
_POLL_SNAPSHOTS = {}


def _poll_key(body):
    return id(body)


def _prune_poll_snapshots():
    """Drop snapshot entries whose document is closed (accessing the
    stored Body's Document then raises).  Keeps the store from
    pinning closed documents forever."""
    dead = []
    for key, rec in list(_POLL_SNAPSHOTS.items()):
        try:
            _ = rec["body"].Document.Name
            _ = rec["body"].Name
        except Exception:
            dead.append(key)
    for key in dead:
        _POLL_SNAPSHOTS.pop(key, None)


def _prop_snapshot(feature):
    """Scalar input-property values of one solid feature, as
    ``{name: repr(value)}``.  Returns {} for a non-solid / unreadable
    feature.  Only the whitelisted scalar types are captured: a
    property change outside the strip shows up here, while link and
    shape churn does not."""
    snap = {}
    if feature is None:
        return snap
    try:
        props = list(feature.PropertiesList)
    except Exception:
        return snap
    for name in props:
        if name in _POLL_PROP_EXCLUDE_NAMES:
            continue
        try:
            ptype = feature.getTypeIdOfProperty(name)
        except Exception:
            continue
        if ptype not in _POLL_PROP_TYPES:
            continue
        try:
            snap[name] = repr(getattr(feature, name))
        except Exception:
            continue
    return snap


def _body_prop_snapshot(body):
    """``{feature Name: _prop_snapshot(feature)}`` for the Body's
    solid features, in Group order."""
    snap = {}
    if body is None:
        return snap
    for feat in body_features(body):
        try:
            snap[feat.Name] = _prop_snapshot(feat)
        except Exception:
            snap[feat.Name] = {}
    return snap


def _store_poll_snapshot(body, snap):
    # R-15: the record carries the live document too, so the close
    # observer can drop exactly this document's entries; installing
    # the observer here means invalidation does not wait for the
    # first rollback-cache use.
    try:
        doc = body.Document
    except Exception:
        doc = None
    _POLL_SNAPSHOTS[_poll_key(body)] = {
        "body": body, "doc": doc, "snap": snap}
    try:
        _ensure_rollback_observer()
    except Exception:
        pass


def seed_poll_snapshot(body):
    """Store the current per-solid property snapshot for ``body`` and
    return it.  The next poll compares against this — call it (or let
    ``poll_correct`` call it) before any out-of-strip edit is expected."""
    snap = _body_prop_snapshot(body)
    _prune_poll_snapshots()
    _store_poll_snapshot(body, snap)
    return snap


def _solid_index(body, feature):
    """Index of ``feature`` in ``body_features(body)``, or -1."""
    for i, feat in enumerate(body_features(body)):
        if _same_feature(feat, feature):
            return i
    return -1


def edit_feature_property(body, feature, prop_name, value):
    """Edit one property of one solid feature — the strip's edit entry
    point (piece 2, D4).  Returns the new Body.Shape volume.

    * Pre-Tip feature (or the Tip itself): the property is set in a
      transaction, then the recompute is BOUNDED to the Tip exactly
      as in ``set_tip()`` — post-Tip features stay pending, volumes
      stale, never executed.
    * Post-Tip feature (Modern behaviour): the Tip rolls FORWARD to
      that feature FIRST, in the SAME transaction as the property
      change, and the recompute is then bounded to the new Tip — the
      edited feature executes normally, features after the new Tip
      stay pending.  The edit is never applied to a feature the model
      has rolled past while the Tip stays behind it: if the Tip did
      not move, the edit did not happen.

    The loud-failure probe (``_bounded_recompute_or_raise``) applies
    in both branches: any post-Tip solid that executed raises
    ``RuntimeError`` instead of returning a silently-wrong model.
    Diagnostics land in ``LAST_EDIT`` (``count``, ``tip_forwarded``,
    ``tip``, ``body_volume``).  ``Suppressed`` / ``Tip`` / link
    properties are refused here — use ``toggle_suppress`` /
    ``set_tip`` for those."""
    if body is None:
        raise RuntimeError("no Body to edit a feature on")
    if feature is None:
        raise RuntimeError("no feature to edit")
    if not _is_solid_feature(feature):
        raise RuntimeError(
            "edit_feature_property: %s is not a PartDesign solid feature"
            % feature.Name)
    if _solid_index(body, feature) < 0:
        raise RuntimeError(
            "edit_feature_property: %s is not in Body %s"
            % (feature.Name, body.Name))
    if prop_name in _POLL_PROP_EXCLUDE_NAMES:
        raise RuntimeError(
            "edit_feature_property: %s is not edited through this entry "
            "point (use toggle_suppress / set_tip)" % prop_name)
    try:
        props = list(feature.PropertiesList)
    except Exception:
        props = []
    if prop_name not in props:
        raise RuntimeError(
            "edit_feature_property: %s has no property %s"
            % (feature.Name, prop_name))
    doc = body.Document
    idx = tip_index(body)
    fidx = _solid_index(body, feature)
    if fidx <= idx:
        # Pre-Tip (or the Tip itself): set the property, bounded
        # recompute to the current Tip.
        doc.openTransaction(
            "Edit %s.%s" % (feature.Name, prop_name))
        try:
            setattr(feature, prop_name, value)
        finally:
            doc.commitTransaction()
        res = _bounded_recompute_or_raise(
            body, body.Tip, "edit %s.%s" % (feature.Name, prop_name))
        tip_forwarded = False
    else:
        # Post-Tip: roll the Tip forward to the edited feature FIRST,
        # in the SAME transaction as the property change, then bounded
        # recompute to the new Tip.  Features after the new Tip stay
        # pending (their probe runs inside _bounded_recompute).
        doc.openTransaction(
            "Edit %s.%s (Tip forward)" % (feature.Name, prop_name))
        try:
            body.Tip = feature
            # Piece 5: maintain the persistent set from the new Tip
            # in the same transaction as the Tip-forward move.
            _write_rollback_excluded(doc, _post_tip_solids_for_doc(doc))
            setattr(feature, prop_name, value)
        finally:
            doc.commitTransaction()
        res = _bounded_recompute_or_raise(
            body, feature, "edit %s.%s" % (feature.Name, prop_name))
        tip_forwarded = True
    LAST_EDIT.clear()
    LAST_EDIT.update({
        "feature": feature.Name,
        "property": prop_name,
        "value": repr(value),
        "count": res["count"],
        "tip_forwarded": tip_forwarded,
        "tip": body.Tip.Name if body.Tip is not None else None,
        "body_volume": res["body_volume"],
        "pre_tip": res["pre_tip"],
        "post_tip": res["post_tip"],
    })
    _apply_tip_visibility(body)
    # Our own edit must not trip the poll: re-seed the snapshot.
    seed_poll_snapshot(body)
    return res["body_volume"]


def insert_after_tip(body, feature):
    """Gate (not rebuild) insert-while-rolled-back (piece 2, D4).
    ``feature`` must already have been created and added to the Body
    the normal way (``body.newObject`` — the core's ``Body::addObject``
    inserts it after the Tip, moves the Tip to it, and rewires
    ``BaseFeature`` both ways; survey §4).  This function VERIFIES
    that — Tip is the new feature, its ``BaseFeature`` is the previous
    solid, the next solid's ``BaseFeature`` is the new feature — and
    then does the bounded recompute to the new Tip with the
    loud-failure probe.  Any mismatch raises ``RuntimeError`` with the
    document left exactly as the core left it (the check is read-only
    until the recompute).  Returns the new Body.Shape volume;
    diagnostics land in ``LAST_INSERT``."""
    if body is None:
        raise RuntimeError("no Body to insert into")
    if feature is None:
        raise RuntimeError("no feature to insert")
    if not _is_solid_feature(feature):
        raise RuntimeError(
            "insert_after_tip: %s is not a PartDesign solid feature"
            % feature.Name)
    feats = body_features(body)
    fidx = _solid_index(body, feature)
    if fidx < 0:
        raise RuntimeError(
            "insert_after_tip: %s is not in Body %s"
            % (feature.Name, body.Name))
    # The core must already have moved the Tip to the new feature.
    if not _same_feature(body.Tip, feature):
        raise RuntimeError(
            "insert_after_tip: Tip did not move to %s (Tip is %s) — "
            "the core insertion did not behave as surveyed"
            % (feature.Name,
               body.Tip.Name if body.Tip is not None else None))
    prev_solid = feats[fidx - 1] if fidx > 0 else None
    next_solid = feats[fidx + 1] if fidx + 1 < len(feats) else None
    try:
        base = feature.BaseFeature
    except Exception:
        base = None
    if prev_solid is None:
        if base is not None:
            raise RuntimeError(
                "insert_after_tip: first solid %s has BaseFeature %s, "
                "expected none" % (feature.Name, base.Name))
    elif not _same_feature(base, prev_solid):
        raise RuntimeError(
            "insert_after_tip: %s.BaseFeature is %s, expected %s"
            % (feature.Name, base.Name if base is not None else None,
               prev_solid.Name))
    if next_solid is not None:
        try:
            next_base = next_solid.BaseFeature
        except Exception:
            next_base = None
        if not _same_feature(next_base, feature):
            raise RuntimeError(
                "insert_after_tip: next solid %s.BaseFeature is %s, "
                "expected %s (chain not rewired forward)"
                % (next_solid.Name,
                   next_base.Name if next_base is not None else None,
                   feature.Name))
    # Piece 5: the core moved the Tip during newObject (outside any
    # strip transaction); maintain the persistent set from the live
    # Tip before the bounded recompute runs.
    _write_rollback_excluded(body.Document,
                             _post_tip_solids_for_doc(body.Document))
    res = _bounded_recompute_or_raise(
        body, feature, "insert %s" % feature.Name)
    LAST_INSERT.clear()
    LAST_INSERT.update({
        "feature": feature.Name,
        "count": res["count"],
        "tip": body.Tip.Name if body.Tip is not None else None,
        "body_volume": res["body_volume"],
        "group": [o.Name for o in list(body.Group)],
        "pre_tip": res["pre_tip"],
        "post_tip": res["post_tip"],
    })
    _apply_tip_visibility(body)
    seed_poll_snapshot(body)
    return res["body_volume"]


def poll_correct(body):
    """Poll catch for edits made OUTSIDE the strip (piece 2, D4).

    A property edit made outside the strip (property editor, tree)
    closes its own transaction before any poll sees it, so the
    same-transaction Tip-forward of ``edit_feature_property`` is not
    literally achievable there.  What the poll CAN do, on the next
    tick, is detect the change (per-solid scalar-property snapshot,
    seeded by the first call / by the strip's own entry points) and
    correct it loudly:

    * changed PRE-Tip (or Tip) property -> bounded recompute to the
      current Tip (the model was stale; post-Tip features stay
      pending, probe enforced);
    * changed POST-Tip property -> Tip rolls forward to that feature
      (its own ``"Tip forward (edit detected)"`` transaction — a
      separate transaction from the user's edit, which already
      closed; the BEHAVIOUR is the Modern one even though the
      mechanism cannot be literally same-transaction), then bounded
      recompute to the new Tip.  The edited feature is never left
      executed while the Tip stays behind it.

    Returns None when nothing changed (and seeds the snapshot on the
    first call for a Body), else a dict describing the correction
    (also recorded in ``LAST_POLL_CORRECTION``).  HX-1 (c): a
    correction is announced as a plain console message, never a
    warning — it is normal operation, and warning-level noise on
    the happy path reads as breakage.  Raises RuntimeError on
    a loud-failure probe trip (a post-Tip solid executed)."""
    if body is None:
        return None
    _prune_poll_snapshots()
    key = _poll_key(body)
    new_snap = _body_prop_snapshot(body)
    rec = _POLL_SNAPSHOTS.get(key)
    # R-15 identity: a record whose stored Body is not this Body
    # (recycled id, stale entry) is not this Body's snapshot —
    # reseed instead of diffing against another document's state.
    if rec is not None and rec.get("body") is not body:
        rec = None
    old_snap = rec["snap"] if rec is not None else None
    if old_snap is None:
        _store_poll_snapshot(body, new_snap)
        return None
    # Changed solids, earliest in Group order first.
    feats = body_features(body)
    changed = []
    for feat in feats:
        old = old_snap.get(feat.Name)
        new = new_snap.get(feat.Name, {})
        if old is None:
            # HX-1 (c): a solid the snapshot never saw was CREATED
            # since the last seed (a guided panel opening, a stock
            # insert) — creation is not an edit.  Treating it as
            # changed made every panel open warn "out-of-strip
            # edit" with every property listed and bounded-
            # recompute the panel's unprofiled feature ("No
            # profile linked" / "Null shape" in the report view
            # before the user did anything — Neal's video).  Seed
            # it silently; a later real edit diffs against this.
            continue
        diff = sorted(
            [n for n in set(old) | set(new) if old.get(n) != new.get(n)])
        if diff:
            changed.append((feat, diff))
    if not changed:
        # Re-seed so newly created solids enter the snapshot.
        _store_poll_snapshot(body, new_snap)
        return None
    idx = tip_index(body)
    # HX-1 (c): with nothing post-Tip there is no rollback to
    # protect — a property-editor edit at the end of the chain is
    # ordinary use, already recomputed by stock.  Correcting it
    # anyway warned "while rolled back" when nothing was rolled
    # back (Neal's "tons of errors, every operation leaves
    # some").  Seed silently and leave the model alone.
    if idx >= len(feats) - 1:
        _store_poll_snapshot(body, new_snap)
        return None
    # The earliest changed solid decides: a post-Tip change anywhere
    # rolls the Tip forward to the EARLIEST changed post-Tip solid
    # (bounded recompute to the new Tip then also picks up any
    # pre-Tip change, which sits before it in the chain).
    post_changed = [f for f, _ in changed
                    if _solid_index(body, f) > idx]
    doc = body.Document
    if post_changed:
        target = post_changed[0]
        diffs = dict((f.Name, d) for f, d in changed)
        # HX-1 (c): a correction is normal operation, not a
        # warning — the report view stays clean on the happy
        # path; LAST_POLL_CORRECTION keeps the record.
        App.Console.PrintMessage(
            "ModernDisplay: %s was edited while the timeline was "
            "rolled back — Tip moved forward to it.\n"
            % target.Name)
        doc.openTransaction(
            "Tip forward (edit detected on %s)" % target.Name)
        try:
            body.Tip = target
            # Piece 5: maintain the persistent set from the new Tip
            # in the same transaction as the Tip-forward move.
            _write_rollback_excluded(doc, _post_tip_solids_for_doc(doc))
        finally:
            doc.commitTransaction()
        res = _bounded_recompute_or_raise(
            body, target, "poll correction (Tip forward to %s)"
            % target.Name)
        kind = "tip-forward"
        corrected_feature = target
    else:
        target = changed[0][0]
        diffs = dict((f.Name, d) for f, d in changed)
        App.Console.PrintMessage(
            "ModernDisplay: %s was edited while the timeline was "
            "rolled back — model updated to the Tip.\n"
            % target.Name)
        res = _bounded_recompute_or_raise(
            body, body.Tip, "poll correction (pre-Tip edit on %s)"
            % target.Name)
        kind = "pre-tip"
        corrected_feature = target
    LAST_POLL_CORRECTION.clear()
    LAST_POLL_CORRECTION.update({
        "kind": kind,
        "feature": corrected_feature.Name,
        "changed": dict((f.Name, d) for f, d in changed),
        "count": res["count"],
        "tip": body.Tip.Name if body.Tip is not None else None,
        "body_volume": res["body_volume"],
    })
    _apply_tip_visibility(body)
    seed_poll_snapshot(body)
    return dict(LAST_POLL_CORRECTION)


# ---------------------------------------------------------------------------
# Piece 3 — save / reload persistence: re-derive pending state from Tip
# ---------------------------------------------------------------------------

# Diagnostics of the last pending-state re-derivation / stale-Body repair.
LAST_REDERIVE = {}
LAST_BODY_REPAIR = {}

_SHAPE_TOL = 0.05  # mm^3 / mm^2 tolerance for Body-vs-Tip shape compare


def _shape_measure(obj):
    """(Volume, Area) of an object's Shape, or (None, None)."""
    try:
        return float(obj.Shape.Volume), float(obj.Shape.Area)
    except Exception:
        return None, None


def body_shape_matches_tip(body, tol=_SHAPE_TOL):
    """True when Body.Shape matches the Tip feature's Shape (Volume +
    Area within tol).  The shape check — not the Touched flag — is the
    stale detector: after an undo/redo of a Tip move the Body stays
    Touched even after its own recompute refreshes it (measured piece
    3, probe P2/P3: Body state [Touched] with the refreshed volume),
    so the flag cannot tell stale from current.  Unreadable shapes
    return True (never trigger a repair on a guess); Tip=None returns
    True."""
    if body is None:
        return True
    try:
        tip = body.Tip
    except Exception:
        return True
    if tip is None:
        return True
    bv, ba = _shape_measure(body)
    tv, ta = _shape_measure(tip)
    if None in (bv, ba, tv, ta):
        return True
    return abs(bv - tv) <= tol and abs(ba - ta) <= tol


def rederive_pending_state(body):
    """Re-derive the pending (Touched) state from the Tip on document
    open (piece 3, D5).  Pure logic — importable from FreeCADCmd.

    WHY (piece-0 §4, measured): opening a rolled-back document does
    NOT recompute post-Tip features, but their Touched flags do not
    reliably survive save/reload — a file saved after a full
    recompute reopens with post-Tip features Up-to-date and stale
    shapes, so a later full recompute does nothing (count 0) and a
    forward scrub just copies the stale Tip shape.  (A file saved in
    the strip's honest state — post-Tip solids enforced Touched, no
    full recompute after — DOES keep the flags across reload, measured
    piece 3 probe P1; re-derivation is still the guarantee, and it is
    idempotent, so the two cases converge.)

    WHAT it does: for every post-Tip SOLID feature (sketches/datums
    are Tip-independent, same rule as piece 1), mark it pending with
    enforceRecompute() if it is not already Touched, then
    body.recompute() to refresh Body.Shape from the Tip shape.  NO
    post-Tip feature executes during the re-derivation itself — the
    probe below raises RuntimeError if any post-Tip solid's volume
    moved.  The Tip feature itself is never executed either (its shape
    may legitimately be stale — an un-recomputed edit saved with the
    rollback — and Body takes that stale Tip shape, exactly as on
    open).

    Returns a dict (also in LAST_REDERIVE): tip, post_tip (names),
    already_touched / newly_touched (names), executed (probe — always
    [] on success), body_volume, changed (True when anything was newly
    touched or Body.Shape moved), reason.  Idempotent: a second call
    returns changed=False with the same touched set.  A Tip at the end
    (no post-Tip solids) or no Tip at all is a no-op (changed=False,
    reason recorded)."""
    if body is None:
        raise RuntimeError("no Body to re-derive pending state for")
    # Piece 5: reconcile the persistent exclusion set from the Tip
    # FIRST — the set in the file is never trusted blindly (it may
    # have been saved by a direct Tip assignment, or corrupted).
    # The reconcile result is recorded in the returned dict.
    try:
        reconciled = reconcile_rollback_excluded(body.Document)
    except Exception:
        reconciled = None
    try:
        tip = body.Tip
    except Exception:
        tip = None
    if tip is None:
        LAST_REDERIVE.clear()
        LAST_REDERIVE.update({
            "tip": None, "post_tip": [], "already_touched": [],
            "newly_touched": [], "executed": [], "body_volume": None,
            "changed": False, "reason": "no-tip",
            "reconciled": reconciled,
        })
        return dict(LAST_REDERIVE)
    post_tip = post_tip_objects(body, tip)
    post_solids = [o for o in post_tip if _is_solid_feature(o)]
    try:
        body_vol_before = float(body.Shape.Volume)
    except Exception:
        body_vol_before = None
    if not post_solids:
        try:
            body_vol = float(body.Shape.Volume)
        except Exception:
            body_vol = None
        LAST_REDERIVE.clear()
        LAST_REDERIVE.update({
            "tip": tip.Name, "post_tip": [o.Name for o in post_tip],
            "already_touched": [], "newly_touched": [], "executed": [],
            "body_volume": body_vol, "changed": False,
            "reason": "tip-at-end",
            "reconciled": reconciled,
        })
        return dict(LAST_REDERIVE)
    post_vol = {}
    for obj in post_solids:
        try:
            post_vol[obj.Name] = float(obj.Shape.Volume)
        except Exception:
            post_vol[obj.Name] = None
    already_touched = []
    newly_touched = []
    unmarked = []
    for obj in post_solids:
        try:
            is_touched = "Touched" in list(obj.State)
        except Exception:
            is_touched = False
        if is_touched:
            already_touched.append(obj.Name)
            continue
        try:
            obj.enforceRecompute()
        except Exception:
            pass
        try:
            marked = "Touched" in list(obj.State)
        except Exception:
            marked = False
        if marked:
            newly_touched.append(obj.Name)
        else:
            unmarked.append(obj.Name)
    if unmarked:
        raise RuntimeError(
            "Timeline rollback FAILED during pending-state "
            "re-derivation: post-Tip object(s) could not be marked "
            "pending (%s)" % (unmarked,))
    # Refresh Body.Shape from the (current) Tip shape — a
    # single-object recompute; it executes the Body only, never a
    # post-Tip feature (measured, survey exp4 / piece-3 probe P3).
    body.recompute()
    executed = []
    for obj in post_solids:
        try:
            now = float(obj.Shape.Volume)
        except Exception:
            now = None
        if post_vol.get(obj.Name) is not None and now is not None \
                and abs(now - post_vol[obj.Name]) > _SHAPE_TOL:
            executed.append(obj.Name)
    try:
        body_vol = float(body.Shape.Volume)
    except Exception:
        body_vol = None
    changed = bool(newly_touched) or (
        body_vol_before is not None and body_vol is not None
        and abs(body_vol - body_vol_before) > _SHAPE_TOL)
    LAST_REDERIVE.clear()
    LAST_REDERIVE.update({
        "tip": tip.Name,
        "post_tip": [o.Name for o in post_tip],
        "already_touched": already_touched,
        "newly_touched": newly_touched,
        "executed": executed,
        "body_volume": body_vol,
        "changed": changed,
        "reason": "rederived" if changed else "already-pending",
        "reconciled": reconciled,
    })
    if executed:
        raise RuntimeError(
            "Timeline rollback FAILED during pending-state "
            "re-derivation: post-Tip object(s) executed (volume "
            "changed: %s) — re-derivation must never execute a "
            "post-Tip feature" % (executed,))
    return dict(LAST_REDERIVE)


def rederive_pending_state_if_needed(body):
    """Poll-path wrapper for rederive_pending_state(): the cheap state
    check — re-derive only when the Tip is mid-chain AND some post-Tip
    solid is NOT Touched.  Returns None when nothing is needed (Tip
    at end, no Tip, or every post-Tip solid already pending), else the
    re-derive dict.  State-based, so it is self-healing across
    undo/redo, stray full recomputes (D6 gap — the strip re-marks the
    executed post-Tip features pending on the next tick; their shapes
    stay the executed ones, which a forward scrub re-executes), and
    documents opened before the strip was live.  Called from
    TimelineStrip.refresh() on every 500 ms tick; in steady state it
    is just a State scan."""
    if body is None:
        return None
    try:
        tip = body.Tip
    except Exception:
        return None
    if tip is None:
        return None
    try:
        post_solids = [o for o in post_tip_objects(body, tip)
                       if _is_solid_feature(o)]
    except Exception:
        return None
    if not post_solids:
        return None
    for obj in post_solids:
        try:
            if "Touched" not in list(obj.State):
                return rederive_pending_state(body)
        except Exception:
            continue
    return None


def repair_stale_body_shape(body):
    """Repair a stale Body.Shape after an undo/redo of a Tip move
    (piece 3, D8 undo/redo half).  Pure logic — importable from
    FreeCADCmd.

    WHY (piece-0 §6, confirmed): undo of a Tip move restores the Tip
    but Body.Shape stays stale until the next recompute (redo the
    same the other way).  The strip's poll cannot see an undo
    transaction — there is no stable Python document-signal observer
    in 1.1.4 — so the 500 ms tick detects the stale Body by shape
    (Body.Shape Volume + Area vs the Tip feature's Shape) and
    re-applies the bounded recompute to the restored Tip, with the
    loud-failure probe.  The shape check is the detector, NOT the
    Touched flag: the Body stays Touched even after its own recompute
    refreshes it while the Tip is Touched (measured piece 3, probe
    P2/P3), so the flag cannot tell stale from current.

    Returns None when Body.Shape already matches the Tip (the
    steady-state no-op, incl. Tip=None), else the bounded-recompute
    result dict (also in LAST_BODY_REPAIR).  Visibility follows the
    restored Tip, as in set_tip()."""
    if body is None:
        return None
    # Piece 5: reconcile the persistent set from the Tip first — an
    # undo/redo of a Tip move restores the Tip but not the set (probe
    # P5-1), so the repair would otherwise recompute against a stale
    # exclusion and skip features it must resume.
    try:
        reconciled = reconcile_rollback_excluded(body.Document)
    except Exception:
        reconciled = None
    if body_shape_matches_tip(body):
        return None
    res = _bounded_recompute_or_raise(
        body, body.Tip, "repair stale Body.Shape after undo/redo")
    _apply_tip_visibility(body)
    LAST_BODY_REPAIR.clear()
    LAST_BODY_REPAIR.update({
        "tip": body.Tip.Name if body.Tip is not None else None,
        "count": res["count"],
        "body_volume": res["body_volume"],
        "pre_tip": res["pre_tip"],
        "post_tip": res["post_tip"],
        "reconciled": reconciled,
    })
    return dict(LAST_BODY_REPAIR)


# ---------------------------------------------------------------------------
# Piece 5 — persistent rollback state: the Document-level exclusion set
# ---------------------------------------------------------------------------

# Diagnostics of the last persistent-set reconciliation.
LAST_RECONCILE = {}

# Last-written persistent exclusion set per LIVE document, keyed by
# the document wrapper's identity: id(doc) -> (doc, [names]). The
# entry holds the wrapper itself, so the id cannot be recycled by a
# different document while the entry exists, and the identity check
# on lookup makes a recycled id harmless anyway. _write_rollback_
# excluded compares against this cache instead of reading the live
# property, and rollback_excluded_names reports it when known.
#
# WHY identity, not the persisted Uid (R-7, closes C-B3): Uid is
# written to the file and read back on restore, so close/reopen or a
# Versions restore in the same session produced a NEW document with
# the SAME Uid and the stale cache silently suppressed the heal
# write. A reopened document is a new wrapper (verified live), so
# identity keying misses the cache and re-reads. An observer also
# drops the entry when the document closes and whenever the
# property changes outside our own writes (the C++ scrub in
# Document::_removeObject, an in-place restore rebuilding the set
# from the persisted names, a user script) — the next use then
# re-reads the live set instead of trusting a stale snapshot.
#
# WHY the cache at all (F11 mode-switch segfault, 2026-12-09):
# historically the live property could not be read safely once it
# held a deleted object, because removeObject did not clean
# Document-level link lists. R-7 fixed that in C++
# (Document::_removeObject scrubs the Document's own link
# properties), so a live read can no longer dangle through any
# delete path. The cache stays as the steady-state no-churn guard
# (wanted == cache -> no write, document never dirtied by the poll)
# and the blind-write heal stays as belt-and-braces: the write path
# never dereferences the old entries (for a Document property the
# container is the Document, so setValues skips backlink
# maintenance), so even a hypothetically poisoned set is healed by
# writing, never read.
_ROLLBACK_WRITTEN = {}
_ROLLBACK_WRITING = set()
_ROLLBACK_OBSERVER = None


class _RollbackCacheObserver(object):
    """Drop a document's cached set when the document closes or the
    property changes outside our own writes (R-7 cache coherence).
    Installed lazily on first cache use; works headless."""

    def slotDeletedDocument(self, doc):
        _ROLLBACK_WRITTEN.pop(id(doc), None)
        _ROLLBACK_WRITING.discard(id(doc))
        # R-15: poll snapshots for the closed document die with it,
        # so a reopened same-named document starts from a fresh
        # seed, never a stale diff.
        for key, rec in list(_POLL_SNAPSHOTS.items()):
            if rec.get("doc") is doc:
                _POLL_SNAPSHOTS.pop(key, None)

    def slotChangedDocument(self, doc, prop):
        if prop == "RollbackExcluded" \
                and id(doc) not in _ROLLBACK_WRITING:
            _ROLLBACK_WRITTEN.pop(id(doc), None)


def _ensure_rollback_observer():
    global _ROLLBACK_OBSERVER
    if _ROLLBACK_OBSERVER is not None:
        return
    try:
        observer = _RollbackCacheObserver()
        App.addDocumentObserver(observer)
        _ROLLBACK_OBSERVER = observer
    except Exception:
        # No observer: identity keying still prevents the
        # close/reopen stale hit; only external-change
        # invalidation is lost.
        pass


def _rollback_cache_names(doc):
    """Cached names for this exact live document, or None."""
    entry = _ROLLBACK_WRITTEN.get(id(doc))
    if entry is None or entry[0] is not doc:
        return None
    return list(entry[1])


def _rollback_cache_store(doc, names):
    _ensure_rollback_observer()
    _ROLLBACK_WRITTEN[id(doc)] = (doc, sorted(names))


def invalidate_rollback_cache(doc=None):
    """Forget the cached set for ``doc`` (or every document). The
    next read/write re-reads the live property. Callers that close
    and reopen a document do not need this — identity keying plus
    the close observer already miss — it exists for explicit
    restore paths and tests."""
    if doc is None:
        _ROLLBACK_WRITTEN.clear()
    else:
        _ROLLBACK_WRITTEN.pop(id(doc), None)


def rollback_excluded_names(doc):
    """Names in the document's persistent exclusion set
    (``doc.RollbackExcluded``), or [] when the document has no such
    property (stock binary) or it is unreadable. Never raises — the
    strip must keep working on a binary without the piece-5 property
    (its bounded calls still carry the per-call exclusion)."""
    if doc is None:
        return []
    cached = _rollback_cache_names(doc)
    if cached is not None:
        return cached
    try:
        names = [o.Name for o in list(doc.RollbackExcluded)
                 if o is not None]
    except Exception:
        return []
    _rollback_cache_store(doc, names)
    return list(names)


def _post_tip_solids_for_doc(doc):
    """Union of post-Tip SOLID features over every PartDesign Body in
    the document, in document order. The persistent set is
    document-wide (Approach C: one set, consulted by every
    recompute), so the re-derivation is document-wide too — a
    per-Body reconcile would leave another Body's stale entries in
    place (TL-04 two-Body case). Sketches/datums are excluded, same
    rule as pieces 1–3: their geometry is Tip-independent."""
    out = []
    if doc is None:
        return out
    try:
        objects = list(doc.Objects)
    except Exception:
        return out
    for obj in objects:
        if not _is_body(obj):
            continue
        try:
            tip = obj.Tip
        except Exception:
            continue
        if tip is None:
            continue
        try:
            post = post_tip_objects(obj, tip)
        except Exception:
            continue
        for o in post:
            if _is_solid_feature(o):
                out.append(o)
    return out


def _write_rollback_excluded(doc, objects, force=False):
    """Write the persistent set (``doc.RollbackExcluded``) to exactly
    ``objects`` (document order). No-op (returns False) when the
    property is absent (stock binary) or already equal — so steady
    state never churns the document. ``force`` writes even when the
    cache already equals the wanted set (the scrub-before-delete
    path, where the live set — not the cache — is what must not
    contain the feature). Returns True when it wrote. Callers that
    move the Tip call this inside the same transaction as the Tip
    assignment, before any recompute runs, so no recompute can ever
    observe Tip-moved-but-set-stale.

    The equality check compares against the identity-keyed cache
    instead of reading the live property, and the write is blind
    (see _ROLLBACK_WRITTEN)."""
    if doc is None:
        return False
    wanted = sorted(o.Name for o in objects)
    cached = _rollback_cache_names(doc)
    if cached is None:
        # First use for this live document: initialise the cache
        # from one live read (safe — the C++ scrub means no entry
        # can dangle, and a file load resolves missing links to
        # None; a stock binary has no such property and returns
        # False here).
        try:
            cached = sorted(
                o.Name for o in list(doc.RollbackExcluded)
                if o is not None)
        except Exception:
            return False
        _rollback_cache_store(doc, cached)
    if cached == wanted and not force:
        return False
    _ROLLBACK_WRITING.add(id(doc))
    try:
        doc.RollbackExcluded = list(objects)
    except Exception:
        return False
    finally:
        _ROLLBACK_WRITING.discard(id(doc))
    _rollback_cache_store(doc, wanted)
    return True


def remove_from_rollback_excluded(doc, feature):
    """Remove one feature from ``doc.RollbackExcluded`` BEFORE the
    feature is deleted, and guarantee it is gone. Returns True when
    the feature is provably not in the set afterwards (removed, was
    never there, or the binary has no such property). RAISES
    RuntimeError when the scrub cannot be proven — callers must
    then NOT delete (R-7 fail-closed; the C++ scrub in
    _removeObject is the backstop, this is the belt-and-braces
    layer and it must not fail open).

    The read is of the live property with the feature still alive.
    With the C++ scrub no earlier entry can be dangling, so the
    read is safe; the write that follows is forced (blind), never
    a cache-equality no-op, so a stale cache cannot leave the
    feature in the live set."""
    if feature is None:
        return True
    if doc is None:
        raise RuntimeError(
            "rollback scrub: no document for %r"
            % (getattr(feature, "Name", feature),))
    try:
        fname = feature.Name
    except Exception as exc:
        raise RuntimeError(
            "rollback scrub: unreadable feature (%s)" % (exc,))
    try:
        has_prop = "RollbackExcluded" in list(doc.PropertiesList)
    except Exception as exc:
        raise RuntimeError(
            "rollback scrub: cannot inspect document (%s)" % (exc,))
    if not has_prop:
        return True
    try:
        current = [o for o in list(doc.RollbackExcluded)
                   if o is not None]
    except Exception as exc:
        raise RuntimeError(
            "rollback scrub: live set unreadable (%s)" % (exc,))
    kept = [o for o in current
            if o is not feature and o.Name != fname]
    if len(kept) == len(current):
        _rollback_cache_store(doc, [o.Name for o in current])
        return True
    if not _write_rollback_excluded(doc, kept, force=True):
        raise RuntimeError(
            "rollback scrub: write failed removing %s" % (fname,))
    if fname in (_rollback_cache_names(doc) or []):
        raise RuntimeError(
            "rollback scrub: %s still in set after write" % (fname,))
    return True


def roll_tip_forward(doc, body, feature):
    """Roll ``body``'s Tip forward to ``feature`` and maintain the
    rollback-excluded set from the new Tip, in the caller's
    transaction (F11: a post-Tip panel feature whose edit changed
    only links never triggers the poll's Tip-forward, so the panel
    moves the Tip itself before recomputing).  Returns False when
    there is nothing to move.  Registered as the leaf-events
    ``roll_tip_forward`` service (R-9) so guided panels never
    import this module."""
    if doc is None or body is None or feature is None:
        return False
    if body.Tip is feature:
        return False
    body.Tip = feature
    _write_rollback_excluded(doc, _post_tip_solids_for_doc(doc))
    return True


def refresh_timeline_strip(ensure=False):
    """Refresh the strip, optionally ensuring its dock first.
    Registered as the leaf-events ``refresh_timeline`` service
    (R-9).  Returns True when a strip was refreshed."""
    if ensure:
        ensure_timeline_dock()
    strip = timeline_strip()
    if strip is None:
        return False
    strip.refresh()
    return True


def reconcile_rollback_excluded(doc):
    """Re-derive the persistent exclusion set from the Tips of every
    PartDesign Body in the document (piece 5, plan §7 risk 7). The
    stored set is NEVER trusted blindly: the correct set is computed
    from the live Tips and written when it differs. Returns a dict
    (also in LAST_RECONCILE): stored_before / stored_after (names),
    changed, reason. Idempotent; a no-op when already exact.

    WHY this exists (measured piece 5, probe P5-1): a Document's own
    properties are NOT transaction participants — setting a Document
    property inside a transaction and then undoing leaves the new
    value in place (a Body's Tip, a DocumentObject property, IS
    restored). So undo/redo of a Tip move restores the Tip but NOT
    the set, and a set saved in a file is only as good as the Tip it
    was saved with. Re-derivation from the live Tip is the repair
    for both: the poll calls this on every tick before re-derive /
    repair, rederive_pending_state calls it first, and
    repair_stale_body_shape calls it first. A stale set therefore
    survives at most one poll tick in the GUI, and never survives a
    re-derive or a repair."""
    if doc is None:
        LAST_RECONCILE.clear()
        LAST_RECONCILE.update({
            "stored_before": [], "stored_after": [], "changed": False,
            "reason": "no-document",
        })
        return dict(LAST_RECONCILE)
    try:
        has_prop = "RollbackExcluded" in list(doc.PropertiesList)
    except Exception:
        has_prop = False
    before = rollback_excluded_names(doc)
    wanted = _post_tip_solids_for_doc(doc)
    changed = _write_rollback_excluded(doc, wanted) if has_prop else False
    after = rollback_excluded_names(doc)
    if not has_prop:
        reason = "no-property"
    elif changed:
        reason = "reconciled"
    else:
        reason = "already-exact"
    LAST_RECONCILE.clear()
    LAST_RECONCILE.update({
        "stored_before": before,
        "stored_after": after,
        "changed": changed,
        "reason": reason,
    })
    return dict(LAST_RECONCILE)


def _apply_tip_visibility(body):
    """Show only the Tip feature; hide features after it.  No-op
    headless (no ViewObject)."""
    features = body_features(body)
    idx = tip_index(body)
    for i, feat in enumerate(features):
        try:
            view = feat.ViewObject
        except Exception:
            continue
        if view is None:
            continue
        try:
            view.Visibility = (i == idx)
        except Exception:
            pass


def model_hidden(body):
    """True when the Body or its Tip feature is hidden — the
    empty-canvas end state (HX-1 (f): Neal's video ends with the
    whole Body greyed/hidden and no obvious way back)."""
    if body is None:
        return False
    try:
        vobj = body.ViewObject
        if vobj is not None and not vobj.Visibility:
            return True
    except Exception:
        pass
    try:
        tip = body.Tip
        if tip is not None:
            vobj = tip.ViewObject
            if vobj is not None and not vobj.Visibility:
                return True
    except Exception:
        pass
    return False


def show_model(body=None):
    """One obvious click back to seeing the model (HX-1 (f)).

    Shows the Body and its Tip feature (the normal PartDesign
    display state); profile sketches stay as they are.  Returns
    True when the model is visible afterwards."""
    if body is None:
        body = active_body()
    if body is None:
        return False
    try:
        if body.ViewObject is not None:
            body.ViewObject.Visibility = True
    except Exception:
        pass
    _apply_tip_visibility(body)
    return not model_hidden(body)


def toggle_suppress(feature):
    """Flip ``feature.Suppressed`` in a normal transaction and recompute.
    REFUSES patterned originals (E3b) with RuntimeError instead of a
    silent no-op.  Returns (new_suppressed, body_volume_or_None)."""
    if feature is None:
        raise RuntimeError("no feature to suppress")
    reason = suppress_blocked_reason(feature)
    if reason is not None:
        raise RuntimeError(reason)
    doc = feature.Document
    doc.openTransaction(
        "Unsuppress %s" % feature.Name if feature.Suppressed else "Suppress %s" % feature.Name
    )
    try:
        feature.Suppressed = not bool(feature.Suppressed)
    finally:
        doc.commitTransaction()
    doc.recompute()
    body = parent_body(feature)
    volume = None
    if body is not None:
        try:
            volume = float(body.Shape.Volume)
        except Exception:
            volume = None
    return bool(feature.Suppressed), volume


def _double_click_edit_enabled():
    """The D8 "Tree double-click" toggle, read live (R-11: it
    governs the timeline double-click meaning too).  The
    parameter name derives from the leaf registry; a failed
    read defaults ON, matching the C++ tree hook."""
    try:
        import ModernDisplayRegistry as _Registry

        param = _Registry.toggle("tree_double_click")["param"]
    except Exception:
        param = "TreeDoubleClickGuidedEdit"
    try:
        group = App.ParamGet(
            "User parameter:BaseApp/Preferences/Mod/ModernDisplay")
        return bool(group.GetBool(param, True))
    except Exception:
        return True


def edit_feature(feature):
    """Open the feature's edit task panel (double-click equivalent).
    Returns True if an edit session started.  Gui only.

    Piece 8: a PartDesign feature the guided panels can drive opens
    its GUIDED panel (with the feature's current values, in one edit
    transaction — Cancel restores the original values); anything
    else falls back to the stock panel.  While any task dialog is
    open the Edit refuses: stacking a setEdit on an open guided
    panel blocks (P5), so the strip never starts an edit it cannot
    finish."""
    import FreeCADGui as Gui

    doc = Gui.ActiveDocument
    if doc is None:
        return False
    try:
        if Gui.Control.activeTaskDialog() is not None:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "Close the open dialog before editing from the "
                "timeline.")
            return False
    except Exception:
        pass
    try:
        import ModernDisplayGuided as Guided

        if Guided.open_guided_edit(feature):
            return True
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: guided edit failed (%s) — opening "
            "the standard dialog instead\n" % exc)
    for target in (feature, feature.Name):
        try:
            doc.setEdit(target, 0)
            return True
        except Exception:
            continue
    try:
        feature.ViewObject.setEdit(0)
        return True
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: could not edit %s (%s)\n" % (feature.Name, exc)
        )
        return False


# ---------------------------------------------------------------------------
# Widget + dock (Gui only)
# ---------------------------------------------------------------------------

_STRIP = None  # the live TimelineStrip widget, if any
_DOCK = None  # the live QDockWidget, if any


def _assembly_timeline_enabled():
    """UI-11: grouped assembly timeline only inside the
    modern chrome with assembly chrome on.  Read from the
    registry leaf so this module never imports the chrome
    layer."""
    try:
        import ModernDisplayRegistry as Registry

        group = App.ParamGet(Registry.PARAM_GROUP)
        chrome = group.GetBool(
            Registry.toggle("modern_chrome")["param"], False)
        assembly = group.GetBool(
            Registry.toggle("modern_chrome_assembly")["param"],
            True)
        return bool(chrome and assembly)
    except Exception:
        return False


def _active_assembly():
    """The assembly in edit in the active view, or None --
    the same read the guided assembly panels make."""
    try:
        import FreeCADGui as Gui

        gui_doc = Gui.ActiveDocument
        if gui_doc is None or gui_doc.ActiveView is None:
            return None
        obj = gui_doc.ActiveView.getActiveObject("assembly")
        if obj is None or obj.TypeId != \
                "Assembly::AssemblyObject":
            return None
        try:
            if not obj.ViewObject.isInEditMode():
                return None
        except Exception:
            pass
        return obj
    except Exception:
        return None


def _joint_kind(obj):
    if obj is None:
        return None
    if hasattr(obj, "JointType") and hasattr(obj, "Reference1"):
        return "joint"
    if hasattr(obj, "ObjectToGround"):
        return "ground"
    if hasattr(obj, "ObjectsToRigidGroup"):
        return "rigid"
    return None


def assembly_timeline_steps(assembly):
    """Grouped assembly steps: [(group, object, label)] --
    components in assembly order (linked instances carry
    their instance number), then relationships.  Pure
    model reading, no Gui."""
    steps = []
    children = [c for c in getattr(assembly, "Group", []) or []
                if c.TypeId != "Assembly::JointGroup"
                and _joint_kind(c) is None]
    counts = {}
    numbers = {}
    for child in children:
        linked = getattr(child, "LinkedObject", None)
        if linked is not None:
            counts[linked.Name] = counts.get(linked.Name, 0) + 1
            numbers[child.Name] = counts[linked.Name]
    grounded = set()
    joints = []
    for obj in getattr(assembly, "OutList", []) or []:
        if obj.TypeId == "Assembly::JointGroup":
            joints = [j for j in getattr(obj, "Group", [])
                      or [] if _joint_kind(j) is not None]
    for joint in joints:
        if _joint_kind(joint) == "ground":
            target = getattr(joint, "ObjectToGround", None)
            if target is not None:
                grounded.add(target.Name)
    for index, child in enumerate(children):
        linked = getattr(child, "LinkedObject", None)
        if linked is not None and child.TypeId in (
                "App::Link", "Assembly::AssemblyLink"):
            base = linked.Label
            if not child.Label.startswith(linked.Label):
                base = child.Label
            label = "%d \u00b7 %s :%d (linked)" % (
                index + 1, base, numbers.get(child.Name, 1))
        else:
            label = "%d \u00b7 %s" % (index + 1, child.Label)
        if child.Name in grounded:
            label += " \u2693 grounded"
        steps.append(("Components", child, label))
    for index, joint in enumerate(joints):
        kind = _joint_kind(joint)
        suppressed = bool(getattr(joint, "Suppressed", False))
        suffix = " (suppressed)" if suppressed else ""
        if kind == "ground":
            target = getattr(joint, "ObjectToGround", None)
            label = "Ground: %s" % (
                target.Label if target is not None
                else joint.Label)
        elif kind == "rigid":
            members = getattr(joint, "ObjectsToRigidGroup",
                              []) or []
            label = "Rigid group (%d components)" % len(members)
        else:
            joint_type = getattr(joint, "JointType", "Joint")
            label = (joint.Label if joint.Label not in (
                joint_type, "Joint")
                else "%s joint" % joint_type)
        steps.append(("Relationships", joint,
                      "%d \u00b7 %s%s"
                      % (index + 1, label, suffix)))
    return steps


class TimelineStrip(object):
    """Qt widget: horizontal feature list + Tip scrub slider + row
    actions.  Built lazily (``build()``) so this module stays
    importable from FreeCADCmd."""

    def __init__(self):
        from PySide import QtCore, QtGui, QtWidgets

        self._QtCore = QtCore
        self._QtGui = QtGui
        self._QtWidgets = QtWidgets
        self._busy = False  # True while applying a Tip move (no feedback)
        self._signature = None
        self._body = None
        self._assembly_mode = False
        self._assembly = None

        self.widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(self.widget)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(2)

        self.list = QtWidgets.QListWidget()
        self.list.setFlow(QtWidgets.QListWidget.LeftToRight)
        self.list.setWrapping(False)
        self.list.setHorizontalScrollMode(
            QtWidgets.QAbstractItemView.ScrollPerPixel
        )
        self.list.setSelectionMode(
            QtWidgets.QAbstractItemView.SingleSelection
        )
        self.list.setMaximumHeight(34)
        self.list.itemClicked.connect(self._on_row_clicked)
        self.list.itemDoubleClicked.connect(self._on_row_double_clicked)
        self.list.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._on_context_menu)
        layout.addWidget(self.list)

        bottom = QtWidgets.QHBoxLayout()
        self.slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
        self.slider.setTickPosition(QtWidgets.QSlider.TicksBelow)
        self.slider.setMinimum(0)
        self.slider.setMaximum(0)
        self.slider.valueChanged.connect(self._on_slider_moved)
        self.slider.sliderReleased.connect(self._on_slider_released)
        bottom.addWidget(self.slider, 1)

        self.tip_label = QtWidgets.QLabel("No body")
        bottom.addWidget(self.tip_label)

        self.btn_tip = QtWidgets.QPushButton("Make current")
        self.btn_tip.setToolTip("Make the selected feature the current one; later features are not applied.")
        self.btn_tip.clicked.connect(self._on_set_tip)
        bottom.addWidget(self.btn_tip)

        self.btn_suppress = QtWidgets.QPushButton("Suppress")
        self.btn_suppress.clicked.connect(self._on_suppress)
        bottom.addWidget(self.btn_suppress)

        self.btn_edit = QtWidgets.QPushButton("Edit")
        self.btn_edit.setToolTip("Open the selected feature for editing")
        self.btn_edit.clicked.connect(self._on_edit)
        bottom.addWidget(self.btn_edit)

        # HX-1 (f): the one obvious click back from a hidden
        # model.  Always present; enabled only while the Body or
        # its Tip is hidden (the empty-canvas end state).
        self.btn_show = QtWidgets.QPushButton("Show model")
        self.btn_show.setObjectName("ModernTimelineShowModel")
        self.btn_show.setToolTip(
            "Show the body and its current feature again")
        self.btn_show.clicked.connect(self._on_show_model)
        self.btn_show.setEnabled(False)
        bottom.addWidget(self.btn_show)

        layout.addLayout(bottom)
        self.reason_label = QtWidgets.QLabel("", self.widget)
        self.reason_label.setObjectName("ModernTimelineReason")
        self.reason_label.setWordWrap(True)
        layout.addWidget(self.reason_label)

        # Poll the active Body: document signals for Group/Tip changes
        # have no stable Python observer in 1.1.4, and a 500 ms poll is
        # cheap (signature compare, rebuild only on change).  This is
        # the same "observe document signals" consumption pattern as
        # ViewProviderBody::updateData, minus the C++ signal hookup.
        self._timer = QtCore.QTimer(self.widget)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(500)
        self.refresh()

    # -- data ---------------------------------------------------------------

    def _current(self):
        body = active_body()
        features = body_features(body)
        return body, features

    def _signature_of(self, body, features):
        if body is None:
            return None
        return (
            body.Name,
            tuple(
                (
                    f.Name,
                    # R-13: rows show the user's Label, so a
                    # rename must rebuild the row.
                    f.Label,
                    _same_feature(f, body.Tip),
                    bool(getattr(f, "Suppressed", False)),
                    feature_error(f),
                )
                for f in features
            ),
        )

    def _refresh_assembly(self, assembly):
        steps = assembly_timeline_steps(assembly)
        sig = ("assembly", assembly.Document.Name,
               assembly.Name, assembly.Label,
               tuple((group, obj.Name, label,
                      bool(getattr(obj, "Suppressed", False)))
                     for group, obj, label in steps))
        self._assembly_mode = True
        self._assembly = assembly
        if sig == self._signature:
            return
        self._signature = sig
        self._body = None
        QtWidgets = self._QtWidgets
        self.list.clear()
        group = None
        for group_name, obj, label in steps:
            if group_name != group:
                group = group_name
                header = QtWidgets.QListWidgetItem(
                    group_name.upper())
                header.setFlags(
                    self._QtCore.Qt.NoItemFlags)
                font = header.font()
                font.setBold(True)
                header.setFont(font)
                header.setData(self._QtCore.Qt.UserRole,
                               ("group", group_name))
                self.list.addItem(header)
            item = QtWidgets.QListWidgetItem(label)
            item.setData(self._QtCore.Qt.UserRole,
                         ("assembly-step", obj.Name))
            item.setToolTip(
                "Click to select. Double-click to %s."
                % ("edit this joint"
                   if group_name == "Relationships"
                   else "make this component active"))
            self.list.addItem(item)
        components = sum(1 for g, _o, _l in steps
                         if g == "Components")
        relationships = len(steps) - components
        self.tip_label.setText(
            "Assembly: %s \u2014 %d components, "
            "%d relationships"
            % (assembly.Label, components, relationships))
        self.tip_label.setStyleSheet("")
        self.slider.setMaximum(0)
        self.slider.setEnabled(False)
        self.slider.hide()
        self.slider.setToolTip(
            "Rollback applies to body features. Assembly "
            "steps are grouped here for selection and "
            "editing; there is no assembly rollback yet.")
        for button in (self.btn_tip, self.btn_suppress,
                       self.btn_edit):
            button.setEnabled(False)
        self.btn_tip.setToolTip(
            "Make current applies to body features, not "
            "assembly steps.")
        self.btn_suppress.setToolTip(
            "Suppress joints from the Assemble panel or "
            "the browser Relationships folder.")
        self.btn_edit.setToolTip(
            "Double-click a joint to edit it, or a "
            "component to make it active.")
        self.reason_label.setText(
            "Assembly timeline: components, then "
            "relationships. Select a step; double-click a "
            "joint to edit it or a component to make it "
            "active.")

    def _selected_assembly_step(self):
        item = self.list.currentItem()
        if item is None or self._assembly is None:
            return None
        data = item.data(self._QtCore.Qt.UserRole)
        if not isinstance(data, tuple) \
                or len(data) != 2 \
                or data[0] != "assembly-step":
            return None
        return self._assembly.Document.getObject(data[1])

    def refresh(self):
        # Piece 9: a sketch edit started outside any guided panel
        # (browser / timeline double-click) arms the flow return
        # here — the strip's 500 ms poll is the watcher that sees a
        # sketch enter edit.  Cheap, state-based no-op when nothing
        # is in edit; guarded, never breaks the UI.  Runs before the
        # signature early-return below so it fires on every tick.
        try:
            import ModernDisplayGuided as _Guided
            _Guided.arm_flow_return_if_sketch_editing()
        except Exception:
            pass
        body, features = self._current()
        # Piece 2 poll catch: an edit made outside the strip (property
        # editor, tree) closes its own transaction before any poll sees
        # it, so the next tick corrects it loudly here — bounded
        # recompute for a pre-Tip change, Tip-forward for a post-Tip
        # one.  First call for a Body only seeds the snapshot.
        # Guarded: a correction failure warns, never breaks the UI,
        # and _busy (our own Tip move in progress) skips it.
        # HX-1 (c): while a guided panel is open, the panel owns
        # the document — its feature is mid-edit (often
        # unprofiled) and its property writes are not
        # out-of-strip edits.  Poll-correcting them bounded-
        # recomputed the unprofiled feature ("No profile
        # linked", "Null shape") and opened a transaction inside
        # the panel's, which also made Cancel's abort a no-op.
        # Seed the snapshot each tick instead, so nothing the
        # panel did reads as an edit after it closes.
        _panel_open = False
        try:
            import ModernDisplayPanelBase as _PanelBase
            _panel_open = _PanelBase.guided_task_panel_open()
        except Exception:
            _panel_open = False
        if _panel_open and body is not None:
            try:
                seed_poll_snapshot(body)
            except Exception:
                pass
        if body is not None and not self._busy and not _panel_open:
            # Piece 5: reconcile the persistent exclusion set from
            # the live Tips FIRST — undo/redo restores a Tip but not
            # the set (Document properties are not transacted, probe
            # P5-1), and a reloaded file's set is never trusted
            # blindly. State-based no-op in steady state (the set is
            # already exact, nothing is written).
            try:
                reconcile_rollback_excluded(body.Document)
            except Exception as exc:
                App.Console.PrintWarning(
                    "ModernDisplay: rollback-set reconciliation failed "
                    "(%s)\n" % exc
                )
            # Piece 3: a document opened rolled back (or a Tip move
            # undone/redone) must have its pending state re-derived
            # and its Body.Shape repaired on the next tick — there is
            # no stable Python document-signal observer in 1.1.4, so
            # the 500 ms poll is the mechanism, same as poll_correct
            # below.  Both are state-based no-ops in steady state
            # (re-derive: every post-Tip solid already Touched;
            # repair: Body.Shape already matches the Tip), guarded
            # like poll_correct: a failure warns, never breaks the UI.
            try:
                rederive_pending_state_if_needed(body)
            except Exception as exc:
                App.Console.PrintWarning(
                    "ModernDisplay: pending-state re-derivation failed "
                    "(%s)\n" % exc
                )
            try:
                repair_stale_body_shape(body)
            except Exception as exc:
                App.Console.PrintWarning(
                    "ModernDisplay: stale Body.Shape repair failed "
                    "(%s)\n" % exc
                )
            try:
                poll_correct(body)
            except Exception as exc:
                App.Console.PrintWarning(
                    "ModernDisplay: poll correction failed (%s)\n" % exc
                )
            body, features = self._current()
        # HX-1 (f): Show model enablement follows live visibility,
        # which the signature does not cover — update it on every
        # tick, before the signature early-return below.
        try:
            hidden = model_hidden(body)
            self.btn_show.setEnabled(hidden)
            if not hidden and not self.reason_label.text():
                self.reason_label.setText(
                    "Show model is not applicable \u2014 the "
                    "model is already visible.")
            elif hidden and "Show model is not applicable" \
                    in self.reason_label.text():
                self.reason_label.setText("")
        except Exception:
            pass
        # HX-1 (a)/(b): a visible sketch must contrast the canvas
        # (eye toggle / theme flip can otherwise show white
        # geometry on a white background).  Idempotent; recolours
        # only when invisible.
        if body is not None:
            try:
                import ModernDisplaySketch as _Sketch
                _Sketch.ensure_visible_sketch_contrast(
                    list(body.Group))
            except Exception:
                pass
        if _assembly_timeline_enabled():
            assembly = _active_assembly()
            if assembly is not None:
                self._refresh_assembly(assembly)
                return
        self._assembly_mode = False
        self._assembly = None
        self.slider.show()
        sig = self._signature_of(body, features)
        if sig == self._signature and body is self._body:
            # Tip position may still have moved without a signature
            # change only if the Tip object itself changed identity —
            # covered by the signature (name-compared, see
            # _same_feature).  Nothing to do.
            return
        self._signature = sig
        self._body = body
        QtWidgets = self._QtWidgets
        self.list.clear()
        if body is None or not features:
            self.tip_label.setText(
                "No body" if body is None else "Body has no features"
            )
            self.slider.setMaximum(0)
            self.slider.setEnabled(False)
            self.btn_tip.setEnabled(False)
            self.btn_suppress.setEnabled(False)
            self.btn_edit.setEnabled(False)
            self.reason_label.setText(
                "No feature to edit yet \u2014 create a feature "
                "first.")
            return
        self.slider.setEnabled(True)
        self.slider.setMaximum(len(features) - 1)
        idx = tip_index(body)
        tip_name = body.Tip.Name if getattr(body, "Tip", None) is not None else None
        # Piece 6 (D8): post-Tip rows are pending — hollow-circle
        # marker plus the theme's disabled-text colour (palette, not
        # a hardcoded grey, so it dims correctly in light and dark
        # themes). Position-based (see pending_row_names), so the
        # marker follows the Tip even before the poll re-derives the
        # transient Touched flags after undo/reload.
        pending = set(pending_row_names(body))
        dim_brush = self._QtGui.QBrush(
            QtWidgets.QApplication.palette().color(
                self._QtGui.QPalette.Disabled, self._QtGui.QPalette.Text
            )
        )
        for i, feat in enumerate(features):
            text = "%d \u00b7 %s" % (i + 1, feat.Label)
            if feat.Name == tip_name:
                text += "  \u25cf current"
            if getattr(feat, "Suppressed", False):
                text += "  ⊘ suppressed"
            if feature_error(feat):
                text += "  ⚠ error"
            if feat.Name in pending:
                text += "  \u25cb later"
            item = QtWidgets.QListWidgetItem(text)
            if feat.Name in pending:
                item.setForeground(dim_brush)
            item.setData(self._QtCore.Qt.UserRole, feat.Name)
            # NOTE: setCurrentItem/setSelected only stick AFTER the item
            # is in the list — calling them before addItem() is silently
            # ignored (proved live: the Tip row lost its current-item
            # state after a suppress + recompute).
            self.list.addItem(item)
            if feat.Name == tip_name:
                item.setSelected(True)
                self.list.setCurrentItem(item)
        if idx >= 0:
            self._set_slider(idx)
            # Piece 6 (D8): visible rollback indicator while rolled
            # back — an amber banner naming the Tip and the pending
            # count; a plain label at the end of the chain. Fixed
            # amber/white reads on both light and dark themes; the
            # stylesheet is cleared when the Tip returns to the end.
            # (The slider-drag label "(release to apply)" overwrites
            # this transiently; refresh() after release restores it.)
            _rolled_back, banner, _n_pending = rollback_indicator(body)
            self.tip_label.setText(banner)
            if _rolled_back:
                self.tip_label.setStyleSheet(
                    "font-weight: bold; background-color: #9a6b00; "
                    "color: white; padding: 2px 6px; border-radius: 3px;"
                )
            else:
                self.tip_label.setStyleSheet("")
        else:
            self.tip_label.setText("Current feature: none")
            self.tip_label.setStyleSheet("")
        self._update_action_states()

    def _set_slider(self, value):
        self._busy = True
        try:
            self.slider.setValue(value)
        finally:
            self._busy = False

    def _selected_feature(self):
        body, features = self._current()
        item = self.list.currentItem()
        if item is None or body is None:
            return body, features, None
        name = item.data(self._QtCore.Qt.UserRole)
        for feat in features:
            if feat.Name == name:
                return body, features, feat
        return body, features, None

    def _update_action_states(self):
        body, features, feat = self._selected_feature()
        has = feat is not None
        self.btn_tip.setEnabled(has)
        self.btn_edit.setEnabled(has)
        if not has:
            self.btn_suppress.setEnabled(False)
            self.btn_suppress.setToolTip("")
            self.btn_suppress.setText("Suppress")
            self.reason_label.setText(
                "Select a feature in the timeline to edit it, "
                "make it current, or suppress it.")
            return
        reason = suppress_blocked_reason(feat)
        if reason is not None:
            self.btn_suppress.setEnabled(False)
            self.btn_suppress.setToolTip(reason)
            self.reason_label.setText(reason)
        else:
            self.reason_label.setText("")
            self.btn_suppress.setEnabled(True)
            self.btn_suppress.setToolTip(
                "Suppress this feature; later features rebuild "
                "without it."
            )
        self.btn_suppress.setText(
            "Unsuppress" if getattr(feat, "Suppressed", False) else "Suppress"
        )

    # -- actions ------------------------------------------------------------

    def _on_row_clicked(self, item):
        if self._assembly_mode:
            obj = self._selected_assembly_step()
            if obj is None:
                return
            try:
                import FreeCADGui as Gui

                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(obj)
            except Exception:
                pass
            return
        body, features, feat = self._selected_feature()
        if feat is None:
            return
        try:
            import FreeCADGui as Gui

            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(feat)
        except Exception:
            pass
        self._update_action_states()

    def _on_row_double_clicked(self, item):
        if self._assembly_mode:
            obj = self._selected_assembly_step()
            if obj is None:
                return
            try:
                import ModernDisplayAssembly as Assembly

                kind = _joint_kind(obj)
                if kind == "joint":
                    Assembly.open_guided_joint_edit(obj)
                elif kind == "ground":
                    Assembly.open_guided_ground_edit(obj)
                elif kind == "rigid":
                    Assembly.open_guided_rigid_edit(obj)
                else:
                    Assembly.activate_object(obj)
            except Exception as exc:
                self.reason_label.setText(
                    "That step could not be opened (%s)."
                    % exc)
            self.refresh()
            return
        # R-11: one double-click meaning everywhere.  With the
        # "Tree double-click" toggle on (default), a timeline
        # double-click edits the feature -- the guided panel
        # when the kind has one, the standard dialog (with the
        # reason said in the status bar) when it does not --
        # exactly like a tree double-click.  Set Tip keeps its
        # own controls: the button, the slider, and the
        # right-click menu.  Toggle off restores the prior
        # behaviour exactly: timeline double-click sets the
        # Tip, tree double-click is the standard dialog.
        if _double_click_edit_enabled():
            self._on_edit()
        else:
            self._on_set_tip()

    def _on_set_tip(self):
        body, features, feat = self._selected_feature()
        if body is None or feat is None:
            return
        try:
            set_tip(body, feat)
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "That feature could not be made current (%s)."
                % exc)
        self.refresh()

    def _on_slider_moved(self, value):
        if self._busy:
            return
        body, features = self._current()
        if 0 <= value < len(features):
            self.tip_label.setText(
                "Current feature: %s (release to apply)" % features[value].Label
            )

    def _on_slider_released(self):
        body, features = self._current()
        value = self.slider.value()
        if body is None or not (0 <= value < len(features)):
            return
        feat = features[value]
        if _same_feature(feat, body.Tip):
            self.refresh()
            return
        try:
            set_tip(body, feat)
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "That feature could not be made current (%s)."
                % exc)
        self.refresh()

    def _on_suppress(self):
        body, features, feat = self._selected_feature()
        if feat is None:
            return
        try:
            toggle_suppress(feat)
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "Suppress was refused: %s" % exc)
        self.refresh()

    def _on_edit(self):
        body, features, feat = self._selected_feature()
        if feat is None:
            return
        edit_feature(feat)

    def _on_show_model(self):
        body, _features = self._current()
        show_model(body)
        self.refresh()

    def _on_context_menu(self, pos):
        QtWidgets = self._QtWidgets
        if self._assembly_mode:
            obj = self._selected_assembly_step()
            if obj is None:
                return
            menu = QtWidgets.QMenu(self.list)
            kind = _joint_kind(obj)
            if kind is not None:
                act_edit = menu.addAction("Edit joint\u2026")
                act_edit.triggered.connect(
                    lambda: self._on_row_double_clicked(
                        self.list.currentItem()))
                joint_type = getattr(obj, "JointType", "")
                act_drive = menu.addAction("Drive joint\u2026")
                if kind == "joint" and joint_type in (
                        "Revolute", "Slider", "Cylindrical"):
                    def drive(obj=obj):
                        import FreeCADGui as Gui

                        Gui.Selection.clearSelection()
                        Gui.Selection.addSelection(obj)
                        Gui.runCommand(
                            "Modern_AssemblyDrive")
                    act_drive.triggered.connect(drive)
                else:
                    act_drive.setEnabled(False)
                    act_drive.setToolTip(
                        "Only Revolute, Slider and "
                        "Cylindrical joints can be driven "
                        "by number.")
            else:
                act_active = menu.addAction("Make active")
                act_active.triggered.connect(
                    lambda: self._on_row_double_clicked(
                        self.list.currentItem()))
            menu.exec_(self.list.mapToGlobal(pos))
            self.refresh()
            return
        body, features, feat = self._selected_feature()
        if feat is None:
            return
        menu = QtWidgets.QMenu(self.list)
        act_tip = menu.addAction("Make current")
        act_tip.triggered.connect(self._on_set_tip)
        reason = suppress_blocked_reason(feat)
        label = "Unsuppress" if getattr(feat, "Suppressed", False) else "Suppress"
        act_sup = menu.addAction(label)
        if reason is not None:
            act_sup.setEnabled(False)
            act_sup.setToolTip(reason)
        act_sup.triggered.connect(self._on_suppress)
        act_edit = menu.addAction("Edit…")
        act_edit.triggered.connect(self._on_edit)
        menu.exec_(self.list.mapToGlobal(pos))
        self.refresh()


def ensure_timeline_dock():
    """Re-create (if needed) and place the timeline dock at the bottom
    of the main window, and show it.  Called on every workbench
    activation and from the menu command: a runtime-added dock is NOT
    restored by Qt on a fresh launch (E2), so this re-creation IS the
    persistence mechanism.  Plain-Qt ``addDockWidget`` (E2: ``Gui``
    has no ``addDockWindow`` / ``DockWindowManager`` attribute).
    Returns the QDockWidget, or None with no GUI."""
    global _STRIP, _DOCK
    try:
        import FreeCADGui as Gui
        from PySide import QtCore, QtWidgets
    except Exception:
        return None
    mw = Gui.getMainWindow()
    if mw is None:
        return None
    dock = mw.findChild(QtWidgets.QDockWidget, STRIP_DOCK_OBJECT_NAME)
    if dock is None:
        strip = TimelineStrip()
        _STRIP = strip
        dock = QtWidgets.QDockWidget(STRIP_DOCK_TITLE, mw)
        dock.setObjectName(STRIP_DOCK_OBJECT_NAME)
        dock.setWidget(strip.widget)
        dock.setAllowedAreas(
            QtCore.Qt.BottomDockWidgetArea | QtCore.Qt.TopDockWidgetArea
        )
        mw.addDockWidget(QtCore.Qt.BottomDockWidgetArea, dock)
        _DOCK = dock
        App.Console.PrintMessage(
            "ModernDisplay: timeline strip created (bottom dock).\n"
        )
    else:
        _DOCK = dock
        # Dock survived but our module-level reference did not (e.g. a
        # module reload): the live TimelineStrip object is still kept
        # alive by its QTimer connection to the docked widget, so the
        # strip keeps refreshing; no rebuild is needed.
    dock.show()
    dock.raise_()
    return dock


def timeline_dock():
    """The live timeline dock, or None."""
    try:
        import FreeCADGui as Gui
        from PySide import QtWidgets

        mw = Gui.getMainWindow()
        if mw is None:
            return None
        return mw.findChild(QtWidgets.QDockWidget, STRIP_DOCK_OBJECT_NAME)
    except Exception:
        return None


def timeline_strip():
    """The live TimelineStrip object, or None."""
    return _STRIP


def hide_timeline_dock():
    dock = timeline_dock()
    if dock is not None:
        dock.hide()
        return True
    return False


def set_comboview_visible(visible):
    """Hide/show the Model panel (ComboView, dock name Std_ComboView /
    objectName 'Model').  Hiding is persistent across restarts (E2);
    it is NOT the strip default — the strip ships at the bottom with
    ComboView left alone.  Returns True if the dock was found."""
    try:
        import FreeCADGui as Gui
        from PySide import QtWidgets

        mw = Gui.getMainWindow()
        if mw is None:
            return False
        dock = mw.findChild(QtWidgets.QDockWidget, "Model")
        if dock is None:
            return False
        dock.setVisible(bool(visible))
        return True
    except Exception:
        return False


def comboview_visible():
    try:
        import FreeCADGui as Gui
        from PySide import QtWidgets

        mw = Gui.getMainWindow()
        if mw is None:
            return None
        dock = mw.findChild(QtWidgets.QDockWidget, "Model")
        if dock is None:
            return None
        return bool(dock.isVisible())
    except Exception:
        return None


# R-9: register timeline services on the leaf events module so
# guided panels call them by name and never import this module
# (kills the Guided -> Timeline lazy-import edge).  The lambdas
# resolve this module's globals at call time, so replacing a
# function at runtime (the gates inject a failing scrub) is
# honoured by the next hook call.
try:
    import ModernDisplayEvents as _Events

    _Events.register_hooks({
        "scrub_rollback": (
            lambda doc, feature:
            remove_from_rollback_excluded(doc, feature)),
        "refresh_timeline": (
            lambda ensure=False:
            refresh_timeline_strip(ensure)),
        "seed_poll_snapshot": (
            lambda body: seed_poll_snapshot(body)),
        "roll_tip_forward": (
            lambda doc, body, feature:
            roll_tip_forward(doc, body, feature)),
    })
except Exception:
    # Registration must never break importing the timeline; the
    # events module's direct scrub fallback stays fail-closed.
    pass
