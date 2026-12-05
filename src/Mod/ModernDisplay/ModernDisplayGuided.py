# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modern UI clone — Piece 1: Guided Extrude (Modern_Extrude).

Gui Python only. Drives the stock App features ``PartDesign::Pad``
(Join / New Body) and ``PartDesign::Pocket`` (Cut) through their public
properties; no stock command is intercepted or replaced, no App/C++
change.

Behaviour is copied from Neal's Modern usage recording
(Modern-Usage-Recording-Notes.md §2 Extrude, §3, §4 C-3/C-4/C-5),
which OVERRIDES the original plan wording where they conflict:

* The dialog opens EMPTY: nothing is pre-selected, the Profiles row
  sits on "Select", and OK stays GREYED until the input is valid.
  The panel never errors on incomplete input — it waits.
* The profile is picked INSIDE the panel, in the canvas: clicking a
  sketch region selects exactly that region ("1 selected"); several
  clicks accumulate ("N selected"). Never the whole sketch, never
  from a list, never pre-selected beforehand.
* Operation is AUTO-DETECTED from intersection: New Body when the new
  volume touches nothing, Join when it touches without overlapping
  (shared face / edge — QA SF-2, Modern's three-way rule), Cut when it
  intersects. The preview shows it: RED translucent = Cut, solid
  colour = Join / New Body, so a wrong default is obvious instantly.
  The Operation dropdown offers a manual override (Automatic / Join /
  Cut / New Body).
* Speed bar: Extrude ≤ ~7 s / ≤ 4 clicks (open dialog, region click,
  type distance, OK), zero stalls, zero modals, zero workbench
  switches.

Flow owned by the panel: ensure document -> ensure Body (auto-create,
the New Sketch ``makeBody`` pattern: SketchWorkflow.cpp
createBodyOrThrow calls ``PartDesignGui::makeBody``) -> ensure sketch
(inline "New sketch" with a plane picker, or the panel waits for the
user to draw one) -> profile picked in-canvas -> length/type/direction
params with live recompute preview from the first keystroke (the
feature object is created on panel open and its properties are written
per change, the same mechanism the stock panel uses) -> OK commits,
Cancel aborts cleanly.

Core helpers (``ensure_document``, ``ensure_body``, ``find_sketches``,
``sketch_is_closed``, ``create_guided_pad``, ``tool_shape``,
``detect_operation``, ``pocket_params_for_interval``) are GUI-optional
so the Piece 0 corpus can drive them headless from FreeCADCmd. The
TaskDialog and the command class need FreeCADGui and are defined only
when it imports.
"""

import FreeCAD as App
import Part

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
# GUI-optional core: document / Body / sketch / Pad / tool shape / operation
# ---------------------------------------------------------------------------

def ensure_document():
    """Return the active document, creating one if none is open."""
    doc = App.ActiveDocument
    if doc is None:
        doc = App.newDocument("Modern")
    return doc


def get_bodies(doc):
    return [o for o in doc.Objects
            if o.isDerivedFrom("PartDesign::Body")]


def active_body(doc):
    """Return the active Body, or the single Body, or None.

    Mirrors the stock auto-activate rule (Utils.cpp getBody: exactly one
    Body is silently auto-activated) without ever opening the modal
    DlgActiveBody.
    """
    bodies = get_bodies(doc)
    if not bodies:
        return None
    if Gui is not None:
        try:
            view = Gui.ActiveDocument.ActiveView
            active = view.getActiveObject("Body")
            if active is not None and active in bodies:
                return active
        except Exception:
            pass
    if len(bodies) == 1:
        return bodies[0]
    return bodies[0]


def ensure_body(doc):
    """Return a Body, auto-creating + activating one when missing.

    The New Sketch ``makeBody`` pattern (SketchWorkflow.cpp,
    createBodyOrThrow, 26.3): ``addObject('PartDesign::Body')`` then
    make it the active Body.  No feature command does this today
    (flow measurement S2); the guided flow does.
    """
    body = active_body(doc)
    if body is not None:
        return body
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    if Gui is not None and getattr(Gui, "ActiveDocument", None) is not None:
        try:
            Gui.ActiveDocument.ActiveView.setActiveObject("Body", body)
        except Exception as exc:  # noqa: BLE001 - activation is best-effort
            App.Console.PrintWarning(
                "Modern_Extrude: could not set active Body (%s)\n" % exc)
    return body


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


def open_endpoints(sketch):
    """Endpoints of open wires, as (x, y) sketch-plane pairs.

    Pure-Python gap location (plan Piece 4 does this properly with
    highlight + fix offers; Piece 1 only names the count/position in
    the inline status so an open sketch never fails silently).
    """
    points = []
    try:
        shape = sketch.Shape
        if shape.isNull():
            return points
        for wire in shape.Wires:
            if wire.isClosed():
                continue
            for vertex in wire.Vertexes:
                p = vertex.Point
                points.append((round(p.x, 3), round(p.y, 3)))
    except Exception:
        pass
    return points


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


def planar_faces(body):
    """(label, (feature, subname)) pairs for planar faces of the Body tip.

    Lets a new sketch attach to an existing planar face, not only to an
    origin plane.  Empty until the Body has a solid.
    """
    faces = []
    try:
        tip = body.Tip
        shape = tip.Shape if tip is not None else None
        if shape is None or shape.isNull():
            return faces
        for i, face in enumerate(shape.Faces):
            surf = face.Surface
            if surf.TypeId == "Part::GeomPlane":
                faces.append(("Face %d of %s" % (i + 1, tip.Label),
                              (tip, "Face%d" % (i + 1))))
    except Exception:
        pass
    return faces


def create_sketch(doc, body, support):
    """Create a sketch in ``body`` attached to ``support``.

    ``support`` is (object, subname) — an origin plane (subname "")
    or a planar face (subname "FaceN").  Returns the sketch.
    """
    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    obj, sub = support
    try:
        sk.AttachmentSupport = [(obj, sub)]
    except Exception:
        sk.Support = [(obj, sub)]
    sk.MapMode = "FlatFace"
    doc.recompute()
    return sk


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
    lo, hi = tool_interval(length, length2, type_, reversed_, midplane)
    if hi - lo <= 0.0:
        return None
    try:
        normal = sketch.Placement.Rotation.multVec(App.Vector(0, 0, 1))
    except Exception:
        normal = App.Vector(0, 0, 1)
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


def _base_shape(body, feature):
    """The Body's existing solid EXCLUDING the feature being edited.

    The feature under edit is itself the Body Tip, so comparing the
    tool against the Tip would compare it against its own solid (a
    fresh Pad always "intersects" itself).  The correct base is the
    feature's BaseFeature — the solid before this feature — or the Tip
    when the feature is not the Tip (e.g. it lives in a new Body).
    Returns None when there is no prior solid.
    """
    try:
        tip = body.Tip
    except Exception:
        return None
    base = None
    if (feature is not None and tip is not None
            and getattr(tip, "Name", None) == getattr(feature, "Name", None)):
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


# ---------------------------------------------------------------------------
# GUI: TaskDialog + command (only when FreeCADGui is available)
# ---------------------------------------------------------------------------

_active_panel = None


if Gui is not None and QtWidgets is not None:

    def _find_ok_button():
        """The task view's OK button, or None.

        The button box is built by the task view from
        getStandardButtons(); the panel finds it under the main window
        so OK can be greyed until the input is valid (Modern's normal
        waiting state — recording §4 C-5).
        """
        try:
            mw = Gui.getMainWindow()
        except Exception:
            return None
        if mw is None:
            return None
        for box in mw.findChildren(QtWidgets.QDialogButtonBox):
            btn = box.button(QtWidgets.QDialogButtonBox.Ok)
            if btn is not None:
                return btn
        return None

    def _suspend_selection_switching():
        """Suspend the piece-(c) selection-driven workbench switching
        while the guided panel is open: picking a sketch region would
        otherwise switch the ribbon to Sketcher mid-dialog, breaking
        the zero-workbench-switches bar.  The observer object is
        removed and re-added on teardown; no parameter is touched.

        Logs a warning when the observer is not found (architect
        SF-6): a silent miss here would leave the switching live
        mid-panel — the exact failure the suspend exists to prevent —
        with no trail.
        """
        try:
            import ModernDisplayCmd as Cmd
            obs = getattr(Cmd, "_SELECTION_OBSERVER", None)
            if obs is None:
                App.Console.PrintWarning(
                    "Modern guided panel: selection observer not found "
                    "— workbench switching stays live while the panel "
                    "is open (architect SF-6)\n")
                return False
            Gui.Selection.removeObserver(obs)
            return True
        except Exception as exc:  # noqa: BLE001 - warn, don't crash
            App.Console.PrintWarning(
                "Modern guided panel: could not suspend selection "
                "switching (%s)\n" % exc)
            return False

    def _resume_selection_switching(suspended):
        if not suspended:
            return
        try:
            import ModernDisplayCmd as Cmd
            obs = getattr(Cmd, "_SELECTION_OBSERVER", None)
            if obs is None:
                App.Console.PrintWarning(
                    "Modern guided panel: selection observer not found "
                    "on resume — switching stays suspended\n")
                return
            Gui.Selection.addObserver(obs)
        except Exception as exc:  # noqa: BLE001 - warn, don't crash
            App.Console.PrintWarning(
                "Modern guided panel: could not resume selection "
                "switching (%s)\n" % exc)

    class _GuidedPickObserver:
        """Selection observer: canvas (or tree) picks become the
        panel's input.  Callback args are NAMES, not objects (verified
        live in ModernDisplayCmd).  Dispatches to the owning panel's
        ``_on_canvas_pick`` / ``_on_canvas_unpick`` hooks, so every
        guided panel shares one observer class (architect SF-1)."""

        def __init__(self, panel):
            self._panel = panel

        def addSelection(self, doc, obj, sub, pnt):
            panel = self._panel
            if panel is None or panel._closed:
                return
            try:
                doc_obj = (App.getDocument(doc) if isinstance(doc, str)
                           else doc)
                target = (doc_obj.getObject(obj)
                          if doc_obj is not None and isinstance(obj, str)
                          else obj)
            except Exception:
                return
            if target is None:
                return
            try:
                panel._on_canvas_pick(target, sub if isinstance(sub, str) else "")
            except (RuntimeError, ReferenceError) as exc:
                # The panel's widgets (or its Body) are gone — its
                # dialog was closed without teardown.  Unregister so
                # this observer can never throw on a later click again.
                App.Console.PrintWarning(
                    "Modern_Extrude: dropping dead pick observer "
                    "(panel %s, closed=%s): %r\n"
                    % (id(panel), getattr(panel, "_closed", "?"), exc))
                try:
                    Gui.Selection.removeObserver(self)
                except Exception:
                    pass

        def removeSelection(self, doc, obj, sub, pnt):
            panel = self._panel
            if panel is None or panel._closed:
                return
            try:
                doc_obj = (App.getDocument(doc) if isinstance(doc, str)
                           else doc)
                target = (doc_obj.getObject(obj)
                          if doc_obj is not None and isinstance(obj, str)
                          else obj)
            except Exception:
                return
            if target is None:
                return
            try:
                panel._on_canvas_unpick(target, sub if isinstance(sub, str) else "")
            except (RuntimeError, ReferenceError):
                try:
                    Gui.Selection.removeObserver(self)
                except Exception:
                    pass

        def clearSelection(self, doc):
            pass

        def setSelection(self, doc):
            pass

    class GuidedPanelBase:
        """Shared shell for the guided Modern panels (architect SF-1).

        Owns the lifecycle every ``Modern_*`` panel repeats, so P2–P10
        subclass it instead of copy-pasting ``GuidedExtrudePanel``:
        pick-observer register/teardown, OK-greying, transaction
        handling incl. the mid-panel commit rule, hide/restore with a
        per-pick-row policy, accept/reject guards, and the feature
        identity contract.

        Subclass hooks (all required unless noted):
        * ``_is_valid()`` — True when the panel's input can commit.
        * ``_sync_feature()`` — make the feature object match the
          panel's resolved input (create/replace + params + preview).
        * ``_refresh_status()`` — update the panel's status/volume
          readouts (and call ``_update_ok_button``).
        * ``_on_canvas_pick(target, sub)`` / ``_on_canvas_unpick``
          — pick-row handlers, called by the shared observer.
        * ``_build_form()`` — build ``self.form`` (called by the
          subclass ``__init__`` after ``super().__init__``).

        Feature identity (architect SF-4) — READ THIS BEFORE P7/P8:
        the panel's feature object is REPLACED whenever the resolved
        operation flips type (Pad <-> Pocket, Revolution <-> Groove —
        the types are distinct, so one object cannot do both). Any
        consumer holding a reference to the created feature (timeline
        strip rows, P7 flow return, P8 Edit opening guided panels)
        MUST track ``panel.feature`` live, never the object the
        command created; ``add_feature_listener`` runs callbacks on
        every replacement. And the P8 EDIT path must not combine
        mid-panel commits with feature replacement: once a sketch
        creation commits the transaction mid-panel, a later Cancel
        removes the current feature but the original feature object
        (if already replaced) is already gone — the pre-edit feature
        is not restorable. The edit path must therefore set
        ``_allow_mid_panel_commit = False`` (or preserve a copy of
        the original feature) before any mid-panel commit can happen.

        Hide-while-picking (architect SF-3): the solid is hidden only
        for pick rows that need it. Register each row with
        ``_register_pick_row(name, hide_solid)`` — sketch/profile
        picks hide the solid (FreeCAD's picker cannot click through
        it), solid picks (P2's axis, P12's Body) show it. The
        pick-through limitation is an accepted deviation (Modern
        keeps the solid visible); no C-item costs pick-through.
        """

        def __init__(self, doc, body, feature):
            self.doc = doc
            self.body = body
            self.feature = feature
            self._feature_body = body
            self._closed = False
            self._torn_down = False
            # The feature lives in the transaction opened by the
            # command.  If a sketch is created mid-panel the command
            # commits that transaction first (so the sketch survives
            # Cancel); then _feature_committed is True and reject()
            # removes the feature explicitly instead of aborting.
            self._feature_committed = False
            self._leaving_for_sketch = False
            self._txn_open = True
            self._applying = False
            # Edit-path guard (architect SF-4): the create path allows
            # mid-panel commits; the P8 edit path must set this False
            # (see the class docstring) before any sketch is created
            # mid-panel.
            self._allow_mid_panel_commit = True
            self._hidden_for_pick = []  # (obj, was_visible) hidden
            self._pick_rows = {}  # name -> hide_solid bool
            self._current_pick_row = None
            self._feature_listeners = []  # callbacks(new_feature)
            self._switching_suspended = _suspend_selection_switching()
            self._observer = _GuidedPickObserver(self)
            try:
                Gui.Selection.addObserver(self._observer)
            except Exception:
                pass

        # -- feature identity (architect SF-4) ------------------------
        def add_feature_listener(self, callback):
            """Register ``callback(new_feature)``, run whenever the
            panel's feature object is replaced.  Consumers MUST track
            ``panel.feature`` live — never cache the created object."""
            self._feature_listeners.append(callback)

        def _set_feature(self, new_feature):
            """Replace the panel's feature object and notify listeners
            (architect SF-4).  All replacements go through here."""
            self.feature = new_feature
            for cb in list(self._feature_listeners):
                try:
                    cb(new_feature)
                except Exception as exc:  # noqa: BLE001 - warn, keep going
                    App.Console.PrintWarning(
                        "Modern guided panel: feature listener failed "
                        "(%s)\n" % exc)

        def _commit_feature_transaction(self):
            """Commit the panel's feature transaction (mid-panel sketch
            creation).  Returns False — and logs a warning — when
            mid-panel commits are disallowed (the P8 edit path, see
            the class docstring); callers must handle that case."""
            if not self._allow_mid_panel_commit:
                App.Console.PrintWarning(
                    "Modern guided panel: mid-panel commit refused "
                    "(edit path — the original feature must survive)\n")
                return False
            if self._txn_open:
                try:
                    self.doc.commitTransaction()
                except Exception:
                    pass
                self._txn_open = False
                self._feature_committed = True
            return True

        # -- hide solid while picking (architect SF-3) -----------------
        def _register_pick_row(self, name, hide_solid):
            """Register a pick row's hide policy: True hides the solid
            while that row is picking (sketch/profile rows), False
            keeps it visible (solid picks: P2 axis, P12 Body)."""
            self._pick_rows[name] = bool(hide_solid)
            if self._current_pick_row is None:
                self._current_pick_row = name

        def _set_pick_row(self, name):
            """Activate a pick row, applying its hide policy now."""
            if name not in self._pick_rows:
                return
            self._current_pick_row = name
            self._apply_pick_visibility()

        def _apply_pick_visibility(self):
            """Apply the current pick row's hide policy."""
            if self._pick_rows.get(self._current_pick_row, False):
                self._hide_solid_for_pick()
            else:
                self._restore_hidden_for_pick()

        def _hide_solid_for_pick(self):
            """Hide the solid under edit (the feature's BaseFeature)
            so the sketch regions are visible and clickable in the
            canvas — but only while the current pick row wants it
            hidden (architect SF-3).  Only while no profile is picked
            (subclasses that pick without a profile override this
            guard by calling it directly)."""
            if getattr(self, "sketch", None) is not None:
                return
            if not self._pick_rows.get(self._current_pick_row, False):
                return
            try:
                base = self.feature.BaseFeature
            except Exception:
                base = None
            if base is None:
                return
            try:
                vobj = base.ViewObject
                if vobj is not None and vobj.Visibility:
                    self._hidden_for_pick.append((base, True))
                    vobj.Visibility = False
            except Exception:
                pass

        def _restore_hidden_for_pick(self):
            for obj, _was in self._hidden_for_pick:
                try:
                    if obj.ViewObject is not None:
                        obj.ViewObject.Visibility = True
                except Exception:
                    pass
            self._hidden_for_pick = []

        # -- OK-greying -------------------------------------------------
        def _update_ok_button(self):
            btn = _find_ok_button()
            if btn is not None:
                try:
                    btn.setEnabled(self._is_valid())
                except Exception:
                    pass

        # -- teardown / OK / Cancel -------------------------------------
        def _teardown(self, restore_hidden=True):
            if self._torn_down:
                return
            self._torn_down = True
            self._closed = True
            try:
                Gui.Selection.removeObserver(self._observer)
            except Exception:
                pass
            _resume_selection_switching(self._switching_suspended)
            if restore_hidden:
                self._restore_hidden_for_pick()
            if self.feature is not None:
                try:
                    self.feature.ViewObject.showPreview(False)
                except Exception:
                    pass
            global _active_panel
            if _active_panel is self:
                _active_panel = None

        def accept(self):
            if self._closed:
                return False
            if not self._is_valid():
                self._refresh_status()
                return False
            self._sync_feature()
            try:
                self.doc.recompute()
            except Exception:
                pass
            if self.feature is None or not self.feature.isValid():
                self._refresh_status()
                return False
            if self._txn_open:
                try:
                    self.doc.commitTransaction()
                except Exception:
                    pass
                self._txn_open = False
            # Select the feature BEFORE teardown: teardown resumes the
            # piece-(c) selection switching, and selecting the feature
            # afterwards would switch the workbench to PartDesign.
            try:
                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(self.feature)
            except Exception:
                pass
            # On OK the previous solid stays hidden behind the new Tip,
            # which is normal PartDesign display — do not restore it.
            self._teardown(restore_hidden=False)
            return True

        def reject(self):
            if self._torn_down:
                # Already torn down (e.g. left for sketch edit) — the
                # feature was committed and must stay.
                return True
            if self._leaving_for_sketch:
                # The panel was closed to enter sketch edit; the feature
                # was already committed and must stay.
                self._teardown(restore_hidden=True)
                return True
            self._teardown(restore_hidden=True)
            if self._txn_open:
                try:
                    self.doc.abortTransaction()
                except Exception:
                    pass
                self._txn_open = False
            elif self._feature_committed and self.feature is not None:
                # Transaction was committed when a sketch was created
                # mid-panel; remove only this panel's own feature.
                try:
                    if self.doc.getObject(self.feature.Name) is not None:
                        self.doc.removeObject(self.feature.Name)
                    self.doc.recompute()
                except Exception:
                    pass
            return True

    class GuidedExtrudePanel(GuidedPanelBase):
        """Python TaskDialog driving PartDesign::Pad / ::Pocket.

        Precedent: Draft's ``_BaseTaskPanel`` /
        ``Gui.Control.showDialog`` (DraftGui.py).  The form is built in
        code (no .ui file); standard buttons are OK/Cancel, with OK
        greyed until a valid profile is picked.
        """

        def __init__(self, doc, body, feature):
            super().__init__(doc, body, feature)
            self._feature_kind = ("Pocket" if feature.TypeId
                                  == "PartDesign::Pocket" else "Pad")
            # Profile state: Modern picks regions in-canvas; the panel
            # opens EMPTY and never pre-selects (recording C-3).
            self.sketch = None
            self._subs = []  # ["InternalFaceN", ...] or [] = whole sketch
            self._edit_sketch = None  # sketch "Edit sketch…" opens
            # Pick rows (architect SF-3): the profile row hides the
            # solid while picking; later rows (P2 axis, P12 Body)
            # register with hide_solid=False.
            self._register_pick_row("profile", hide_solid=True)
            self._build_form()
            self._refresh_profile_section()
            self._update_ok_button()
            self._refresh_status()
            try:
                self.feature.ViewObject.showPreview(True)
            except Exception:
                pass
            # Sketches must be visible to be clicked in the canvas
            # (Modern keeps the sketch visible beside the solid).
            try:
                for sk in find_sketches(self.doc, self.body):
                    if hasattr(sk, "ViewObject") and sk.ViewObject is not None:
                        sk.ViewObject.Visibility = True
            except Exception:
                pass
            # The existing solid would occlude the sketch regions in
            # the canvas (its top face sits over them), so while no
            # profile is picked yet the solid is hidden — the regions
            # become visible and clickable. It returns the moment a
            # profile is picked, or on Cancel / leaving for the sketch.
            # (Modern keeps the solid visible; the clone cannot pick
            # through it, so hiding-while-picking is the P1 answer.)
            self._hide_solid_for_pick()

        # -- form ---------------------------------------------------------
        def _build_form(self):
            form = QtWidgets.QWidget()
            layout = QtWidgets.QVBoxLayout(form)

            title = QtWidgets.QLabel("<b>Modern Extrude</b>")
            layout.addWidget(title)

            # Target Body (architect SF-5): when several Bodies exist
            # and none is active, active_body() silently picks the
            # first — the panel shows which one it targeted (the
            # picker itself is Piece 7's job).
            self.body_label = QtWidgets.QLabel(
                "Body: %s" % self.body.Label)
            layout.addWidget(self.body_label)

            self.status_label = QtWidgets.QLabel()
            self.status_label.setWordWrap(True)
            layout.addWidget(self.status_label)

            # Profiles row — Modern: "Profiles: Select" until picked.
            layout.addWidget(QtWidgets.QLabel("Profiles:"))
            prof_row = QtWidgets.QHBoxLayout()
            self.profile_btn = QtWidgets.QPushButton("Select")
            self.profile_btn.setToolTip(
                "Click a sketch region in the canvas to select the "
                "profile. Several clicks accumulate (\"N selected\").")
            self.profile_btn.clicked.connect(self._on_profile_button)
            prof_row.addWidget(self.profile_btn, 1)
            self.clear_btn = QtWidgets.QPushButton("Clear")
            self.clear_btn.setToolTip("Clear the profile selection.")
            self.clear_btn.clicked.connect(self._on_clear_profile)
            prof_row.addWidget(self.clear_btn)
            layout.addLayout(prof_row)

            plane_row = QtWidgets.QHBoxLayout()
            plane_row.addWidget(QtWidgets.QLabel("New sketch on:"))
            self.plane_combo = QtWidgets.QComboBox()
            plane_row.addWidget(self.plane_combo, 1)
            self.new_sketch_btn = QtWidgets.QPushButton("New sketch")
            self.new_sketch_btn.setToolTip(
                "Create a sketch on the chosen plane. Draw it, then "
                "click its region in the canvas.")
            self.new_sketch_btn.clicked.connect(self._on_new_sketch)
            plane_row.addWidget(self.new_sketch_btn)
            layout.addLayout(plane_row)

            self.edit_sketch_btn = QtWidgets.QPushButton("Edit sketch…")
            self.edit_sketch_btn.setToolTip(
                "Close this panel (the extrude stays) and open the "
                "sketch to draw. Run Modern Extrude again when the "
                "sketch is ready — returning straight to this panel "
                "is Piece 5.")
            self.edit_sketch_btn.clicked.connect(self._on_edit_sketch)
            layout.addWidget(self.edit_sketch_btn)

            # Operation row — auto-detected, manual override offered.
            op_row = QtWidgets.QHBoxLayout()
            op_row.addWidget(QtWidgets.QLabel("Operation:"))
            self.operation_combo = QtWidgets.QComboBox()
            self.operation_combo.addItems(
                ["Automatic", "Join", "Cut", "New Body"])
            self.operation_combo.currentIndexChanged.connect(
                self._on_params_changed)
            op_row.addWidget(self.operation_combo, 1)
            layout.addLayout(op_row)
            self.operation_label = QtWidgets.QLabel()
            self.operation_label.setWordWrap(True)
            layout.addWidget(self.operation_label)

            # Parameters
            layout.addWidget(QtWidgets.QLabel("Extrude:"))
            grid = QtWidgets.QGridLayout()

            grid.addWidget(QtWidgets.QLabel("Type:"), 0, 0)
            self.type_combo = QtWidgets.QComboBox()
            self.type_combo.addItems(
                ["Dimension", "Two dimensions", "Up to last"])
            self.type_combo.currentIndexChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.type_combo, 0, 1)

            grid.addWidget(QtWidgets.QLabel("Length:"), 1, 0)
            self.length_spin = QtWidgets.QDoubleSpinBox()
            self.length_spin.setRange(0.0, 100000.0)
            self.length_spin.setValue(10.0)
            self.length_spin.setSuffix(" mm")
            self.length_spin.setDecimals(3)
            self.length_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.length_spin, 1, 1)

            grid.addWidget(QtWidgets.QLabel("Length 2:"), 2, 0)
            self.length2_spin = QtWidgets.QDoubleSpinBox()
            self.length2_spin.setRange(0.0, 100000.0)
            self.length2_spin.setValue(10.0)
            self.length2_spin.setSuffix(" mm")
            self.length2_spin.setDecimals(3)
            self.length2_spin.setEnabled(False)
            self.length2_spin.valueChanged.connect(
                self._on_params_changed)
            grid.addWidget(self.length2_spin, 2, 1)

            layout.addLayout(grid)

            self.reversed_check = QtWidgets.QCheckBox("Reversed")
            self.reversed_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.reversed_check)
            self.midplane_check = QtWidgets.QCheckBox("Midplane")
            self.midplane_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.midplane_check)

            self.recompute_check = QtWidgets.QCheckBox(
                "Recompute on change (live preview)")
            self.recompute_check.setChecked(True)
            self.recompute_check.setToolTip(
                "When off, parameter edits do nothing visible until "
                "OK — the stock panel goes dead the same way (S13).")
            self.recompute_check.stateChanged.connect(
                self._on_params_changed)
            layout.addWidget(self.recompute_check)

            self.volume_label = QtWidgets.QLabel()
            layout.addWidget(self.volume_label)
            layout.addStretch(1)

            self.form = form
            self._plane_entries = []  # (label, (obj, subname))

        def getStandardButtons(self):
            return (QtWidgets.QDialogButtonBox.Ok
                    | QtWidgets.QDialogButtonBox.Cancel)

        def isAllowedAlterDocument(self):
            return True

        # -- profile ------------------------------------------------------
        def _refresh_profile_section(self):
            self._applying = True
            try:
                self._plane_entries = [
                    (label, (obj, "")) for label, obj in
                    origin_planes(self.body)]
                self._plane_entries += planar_faces(self.body)
                self.plane_combo.clear()
                for label, _support in self._plane_entries:
                    self.plane_combo.addItem(label)
                self.edit_sketch_btn.setEnabled(
                    self._edit_sketch is not None)
            finally:
                self._applying = False

        def _profile_count(self):
            if self.sketch is None:
                return 0
            if self._subs:
                return len(self._subs)
            return 1

        def _update_profile_button(self):
            n = self._profile_count()
            if n == 0:
                self.profile_btn.setText("Select")
            elif n == 1:
                self.profile_btn.setText("1 selected")
            else:
                self.profile_btn.setText("%d selected" % n)
            self.clear_btn.setEnabled(n > 0)

        def _on_profile_button(self):
            self.status_label.setText(
                "Click a sketch region in the canvas to select the "
                "profile. Several clicks accumulate; the profile area "
                "shows below once picked.")

        def _on_clear_profile(self):
            self.sketch = None
            self._subs = []
            self._sync_feature()
            self._hide_solid_for_pick()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _on_canvas_pick(self, target, sub):
            if self._applying or self._closed:
                return
            if not target.isDerivedFrom("Sketcher::SketchObject"):
                if target.isDerivedFrom("Part::Feature"):
                    self.status_label.setText(
                        "Pick a sketch region, not a solid face — the "
                        "profile comes from a sketch.")
                return
            if not self.body.hasObject(target):
                self.status_label.setText(
                    "That sketch belongs to another Body — cross-Body "
                    "profiles arrive with ShapeBinder in Piece 7.")
                return
            if sub.startswith("InternalFace"):
                if self.sketch is not None and self.sketch != target:
                    # A region of another sketch replaces the profile.
                    self.sketch = target
                    self._subs = [sub]
                elif self.sketch is None:
                    self.sketch = target
                    self._subs = [sub]
                elif sub not in self._subs:
                    if self._subs:
                        self._subs.append(sub)
                    else:
                        # Whole sketch was the profile; a region pick
                        # narrows it to that region.
                        self._subs = [sub]
                else:
                    return  # already selected
            elif sub == "":
                # Whole sketch (e.g. tree click).
                if self.sketch is target and not self._subs:
                    return
                self.sketch = target
                self._subs = []
            else:
                # Edge/vertex pick: not a profile.
                self.status_label.setText(
                    "Pick a closed region (the face), not an edge — "
                    "click inside the rectangle.")
                return
            self._edit_sketch = target
            self._restore_hidden_for_pick()
            self._sync_feature()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()
            # QA SF-4: the Length field takes focus when the profile
            # becomes valid, so typing goes straight there — no extra
            # click on the field, and the counted flow is honestly
            # 4 actions (open, region click, type, OK).
            if self._is_valid():
                try:
                    self.length_spin.setFocus()
                except Exception:
                    pass

        def _on_canvas_unpick(self, target, sub):
            if self._applying or self._closed:
                return
            if self.sketch is None or target != self.sketch:
                return
            if sub.startswith("InternalFace") and sub in self._subs:
                self._subs.remove(sub)
                if not self._subs:
                    self.sketch = None
            elif sub == "":
                self.sketch = None
                self._subs = []
            else:
                return
            self._sync_feature()
            if self.sketch is None:
                self._hide_solid_for_pick()
            self._update_profile_button()
            self._update_ok_button()
            self._refresh_status()

        def _on_new_sketch(self):
            if not self._plane_entries:
                self.status_label.setText(
                    "No plane is available to sketch on — the Body "
                    "has no origin. This should not happen; report it.")
                return
            label, support = self._plane_entries[
                self.plane_combo.currentIndex()]
            # Commit the feature transaction first so the new sketch is
            # NOT part of it and survives a later Cancel (base helper;
            # refused on the P8 edit path — see GuidedPanelBase).
            self._commit_feature_transaction()
            try:
                self.doc.openTransaction("Modern New Sketch")
                sk = create_sketch(self.doc, self.body, support)
                self.doc.commitTransaction()
            except Exception as exc:  # noqa: BLE001 - report inline
                try:
                    self.doc.abortTransaction()
                except Exception:
                    pass
                self.status_label.setText(
                    "Could not create the sketch on %s: %s"
                    % (label, exc))
                return
            self._edit_sketch = sk
            try:
                if hasattr(sk, "ViewObject") and sk.ViewObject is not None:
                    sk.ViewObject.Visibility = True
            except Exception:
                pass
            self._refresh_profile_section()
            self.status_label.setText(
                "Sketch created on %s — press “Edit sketch…” to draw "
                "it, then run Modern Extrude again and click the "
                "region in the canvas." % label)
            self._refresh_status()

        def _on_edit_sketch(self):
            sk = self._edit_sketch or self.sketch
            if sk is None:
                return
            # Commit the feature so it survives leaving the panel, then
            # close the dialog and enter sketch edit.  Returning
            # straight to this panel is Piece 5; for Piece 1 the user
            # re-runs Modern Extrude when the sketch is ready.
            self._commit_feature_transaction()
            self._leaving_for_sketch = True
            # closeDialog() does NOT call reject() (verified live):
            # tear down explicitly here, or this panel's selection
            # observer stays registered with deleted widgets and
            # throws on every later canvas click.
            self._teardown(restore_hidden=True)
            try:
                Gui.Control.closeDialog()
            except Exception:
                pass
            try:
                Gui.ActiveDocument.setEdit(sk.Name)
            except Exception as exc:  # noqa: BLE001 - report, don't crash
                App.Console.PrintWarning(
                    "Modern_Extrude: could not open sketch edit (%s)\n"
                    % exc)

        # -- operation + feature sync --------------------------------------
        def _pad_type(self):
            type_map = {"Dimension": "Length",
                        "Two dimensions": "TwoLengths",
                        "Up to last": "UpToLast"}
            return type_map.get(self.type_combo.currentText(), "Length")

        def _resolved_operation(self):
            """("Join" | "Cut" | "NewBody", auto: bool)."""
            choice = self.operation_combo.currentText()
            if choice != "Automatic":
                return ({"Join": "Join", "Cut": "Cut",
                         "New Body": "NewBody"}[choice], False)
            if self.sketch is None:
                return ("NewBody", True)
            op = detect_operation(
                self.body, self.sketch, self._subs,
                self.length_spin.value(), self.length2_spin.value(),
                self._pad_type(), self.reversed_check.isChecked(),
                self.midplane_check.isChecked(),
                feature=self.feature)
            return (op, True)

        def _sync_feature(self):
            """Make the feature object match the resolved operation.

            Join / New Body -> PartDesign::Pad; Cut -> PartDesign::Pocket
            (same tool interval, mirrored into Pocket params).
            Switching deletes and recreates the feature inside the
            panel's transaction.  "New Body" stays in this Body for
            Piece 1: the label/preview still say New Body (Modern
            semantics — a separate solid), but a second Body object
            would need the profile sketch to move across Bodies
            (Piece 7 ShapeBinder).  The earlier code created that
            Body when the Tip became valid — but the Tip IS this
            feature once it computes, so the check was
            self-referential: typing a length moved the Pad into a
            new Body001, left Body empty, and the next panel opened
            on Body001 where the sketch does not live.  A disjoint
            second solid is VALID on 26.3 (PartDesign 1.0+ allows
            several solids per Body — measured: two disjoint 10x10
            Pads give 2 solids, 2000 mm^3); the gap is browser Body
            semantics (one Body with two solids, not Body1/Body2),
            not validity — see the results doc correction (QA SF-3).
            """
            if self.sketch is None:
                self._apply_preview_color()
                return
            op, _auto = self._resolved_operation()
            want_kind = "Pocket" if op == "Cut" else "Pad"
            want_body = self.body
            if (self._feature_kind != want_kind
                    or self._feature_body != want_body):
                self._replace_feature(want_kind, want_body)
            else:
                self._apply_params()
            self._apply_preview_color()
            if self.recompute_check.isChecked():
                try:
                    self.doc.recompute()
                except Exception:
                    pass

        def _replace_feature(self, kind, body):
            old = self.feature
            try:
                if old is not None:
                    try:
                        old.ViewObject.showPreview(False)
                    except Exception:
                        pass
                    self.doc.removeObject(old.Name)
            except Exception:
                pass
            if kind == "Pocket":
                feat = self.doc.addObject("PartDesign::Pocket", "Pocket")
            else:
                feat = self.doc.addObject("PartDesign::Pad", "Pad")
            body.addObject(feat)
            self._set_feature(feat)  # notifies listeners (SF-4)
            self._feature_kind = kind
            self._feature_body = body
            self._apply_params()
            try:
                feat.ViewObject.showPreview(True)
            except Exception:
                pass

        def _apply_params(self):
            if self.feature is None:
                return
            type_ = self._pad_type()
            self.length2_spin.setEnabled(type_ == "TwoLengths")
            if self.sketch is not None:
                try:
                    if self._subs:
                        self.feature.Profile = (self.sketch, list(self._subs))
                    else:
                        self.feature.Profile = self.sketch
                except Exception:
                    pass
            try:
                if self._feature_kind == "Pocket":
                    lo, hi = tool_interval(
                        self.length_spin.value(),
                        self.length2_spin.value(), type_,
                        self.reversed_check.isChecked(),
                        self.midplane_check.isChecked())
                    if type_ == "UpToLast":
                        self.feature.Type = "ThroughAll"
                        self.feature.Length = 10.0
                    else:
                        ptype, plen, plen2, prev, pmid = \
                            pocket_params_for_interval(lo, hi)
                        self.feature.Type = ptype
                        self.feature.Length = float(plen)
                        self.feature.Length2 = float(plen2)
                        self.feature.Reversed = bool(prev)
                        self.feature.Midplane = bool(pmid)
                else:
                    self.feature.Type = type_
                    self.feature.Length = float(self.length_spin.value())
                    self.feature.Length2 = float(self.length2_spin.value())
                    self.feature.Reversed = bool(
                        self.reversed_check.isChecked())
                    self.feature.Midplane = bool(
                        self.midplane_check.isChecked())
            except Exception:
                pass

        def _apply_preview_color(self):
            """RED translucent = Cut, solid colour = Join / New Body
            (recording §4 C-4).  The preview node is translucent by
            stock design (defaultTransparency 0.8); the colour is the
            signal, set through the ViewProviderPreviewExtension's
            PreviewColor property."""
            if self.feature is None:
                return
            try:
                vobj = self.feature.ViewObject
                if vobj is None:
                    return
                op, _auto = self._resolved_operation()
                if op == "Cut" and self.sketch is not None:
                    vobj.PreviewColor = (1.0, 0.0, 0.0)
                else:
                    try:
                        vobj.PreviewColor = tuple(vobj.ShapeColor)[:3]
                    except Exception:
                        vobj.PreviewColor = (0.8, 0.8, 0.8)
            except Exception:
                pass

        # -- parameters / live preview ------------------------------------
        def _on_params_changed(self, _value=None):
            if self._applying:
                return
            self._sync_feature()
            self._update_ok_button()
            self._refresh_status()

        def _is_valid(self):
            if self.sketch is None:
                return False
            if self._subs:
                return True
            # Whole-sketch profile: EVERY wire must be closed (arch
            # SF-2 / note 6).  sketch_is_closed is true when ANY wire
            # is closed, so a mixed sketch used to pass validation and
            # fail only at accept() — the S15 pattern.  OK stays greyed
            # until the profile can actually build.
            if not sketch_fully_closed(self.sketch):
                return False
            type_ = self._pad_type()
            if type_ in ("Length", "TwoLengths"):
                if self.length_spin.value() <= 0.0:
                    return False
                if (type_ == "TwoLengths"
                        and self.length2_spin.value() <= 0.0):
                    return False
            return True

        def _refresh_status(self):
            op, auto = self._resolved_operation()
            op_names = {"Join": "Join", "Cut": "Cut", "NewBody": "New Body"}
            if self.sketch is None:
                if find_sketches(self.doc, self.body):
                    msgs = ["Click a sketch region in the canvas to "
                            "select the profile — the dialog waits here "
                            "until you do."]
                    if self._hidden_for_pick:
                        msgs.append("The existing solid is hidden while "
                                    "you pick, so the regions are visible.")
                else:
                    msgs = ["No sketch yet — pick a plane above and "
                            "press “New sketch”, or draw a sketch first."]
                self.operation_label.setText("Operation: —")
            else:
                if not self._subs and not sketch_fully_closed(self.sketch):
                    pts = open_endpoints(self.sketch)
                    msgs = ["Sketch “%s” is not fully closed, so the "
                            "feature cannot build yet. Open ends at %s. "
                            "Draw a closed profile (Edit sketch…), mark "
                            "the open lines construction, or pick "
                            "another region."
                            % (self.sketch.Label,
                               pts if pts else "unknown positions")]
                else:
                    faces = profile_faces(self.sketch, self._subs)
                    area = sum(f.Area for f in faces) if faces else 0.0
                    n = self._profile_count()
                    msgs = ["%d profile%s · Area: %.1f mm² — adjust the "
                            "length, the preview updates as you type."
                            % (n, "s" if n != 1 else "", area)]
                if auto:
                    if op == "Cut":
                        self.operation_label.setText(
                            "Operation: Cut (auto — intersects the "
                            "existing solid; preview is red)")
                    elif op == "Join":
                        self.operation_label.setText(
                            "Operation: Join (auto — touches the "
                            "existing solid without overlapping)")
                    else:
                        self.operation_label.setText(
                            "Operation: New Body (auto — the new volume "
                            "touches nothing)")
                else:
                    self.operation_label.setText(
                        "Operation: %s (manual override)"
                        % op_names[op])
            self.status_label.setText(" ".join(msgs))
            vol = pad_volume(self.feature) if self.feature is not None else None
            if vol is not None:
                self.volume_label.setText("Volume: %.1f mm³" % vol)
            elif self.sketch is not None:
                self.volume_label.setText(
                    "Volume: — (feature is not valid with these settings)")
            else:
                self.volume_label.setText("Volume: —")
            self._update_profile_button()
            self._update_ok_button()


    class ModernExtrudeCommand:
        """Guided Extrude — Modern-style extrude driving PartDesign::Pad
        (Join / New Body) or ::Pocket (Cut)."""

        def GetResources(self):
            return {
                "MenuText": "Modern Extrude…",
                "ToolTip": "Guided extrude: creates the Body and sketch "
                           "if needed, then extrudes a region you click "
                           "in the canvas, with a live preview. Drives "
                           "PartDesign::Pad / ::Pocket.",
            }

        def Activated(self):
            global _active_panel
            if _active_panel is not None and not _active_panel._closed:
                if Gui.Control.activeTaskDialog() is not None:
                    # A guided panel is genuinely open — don't stack a
                    # second one on the same Body (architect note 1:
                    # _active_panel is the re-entry guard;
                    # GuidedPanelBase clears it on teardown).
                    App.Console.PrintWarning(
                        "Modern_Extrude: a guided panel is already open\n")
                    return
                # Stale: the dialog was closed without teardown (e.g. an
                # external closeDialog, or a harness force-close). The
                # panel's widgets are gone; reap it so the command is
                # not bricked, then proceed.
                App.Console.PrintWarning(
                    "Modern_Extrude: reaping a stale guided panel\n")
                try:
                    _active_panel._teardown()
                except Exception:
                    pass
                _active_panel = None
            doc = ensure_document()
            body = ensure_body(doc)
            # The panel opens EMPTY (recording C-3): nothing is
            # pre-selected, not even a selected or single sketch. The
            # profile is picked in-canvas inside the panel.
            doc.openTransaction("Modern Extrude")
            try:
                pad = doc.addObject("PartDesign::Pad", "Pad")
                body.addObject(pad)
                pad.Length = 10.0
                # No Profile yet, no recompute: the Pad is invalid until
                # a region is picked; recomputing now would only log a
                # spurious "no profile" error.
            except Exception as exc:  # noqa: BLE001 - abort, report
                doc.abortTransaction()
                App.Console.PrintError(
                    "Modern_Extrude: could not create the Pad (%s)\n"
                    % exc)
                raise
            panel = GuidedExtrudePanel(doc, body, pad)
            _active_panel = panel
            Gui.Control.showDialog(panel)
            # The task view builds the OK/Cancel buttons after
            # showDialog returns; grey OK once they exist.
            try:
                QtCore.QTimer.singleShot(0, panel._update_ok_button)
            except Exception:
                pass

        def IsActive(self):
            return True

else:
    # FreeCADCmd: no Gui, so no panel and no command class.  The core
    # helpers above are still importable for the headless corpus.
    ModernExtrudeCommand = None
    GuidedExtrudePanel = None
