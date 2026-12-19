# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay Form tools (F19) — Gui-layer Python only.

Surfaces the vendored Forms workbench inside Modern Display mode: a
"Form" entry in the task strip opens this guided panel (primitive
cage -> subdivide -> push/pull -> convert/check the smooth BRep
solid), and the command palette tags the Form commands as their own
section.  The Forms workbench itself is unchanged and stays reachable
from the stock workbench menu; this module only drives its public
Python API (``Forms.create_*``, ``Forms.make_editable``,
``Forms.subdivide_faces``) and the cage properties it publishes.

What is guided here: creating a primitive cage (box / cylinder /
sphere / quadball / torus / tube / face), subdividing every logical
cage face, pushing/pulling the extreme control points of one side by
a typed distance, and converting/checking the result (recompute +
plain-words report: volume, maximum deviation, closed/valid, solid
count).  The cage's Shape is already the converted smooth BRep, so
"convert" is a recompute plus an honest report, never a silent claim
(D6: an open or invalid result says so in the status line).

What is not yet guided: the finer cage operations (crease, bridge,
weld, match, insert edge/point, thicken, pipe-from-path, symmetry)
stay in the stock Forms workbench — the panel's "Edit cage in canvas"
button hands the selected form to that workbench's edit session
rather than forcing an App change into this piece.

D8 off-switch: the strip "Form tools" toggle, persisted as the
``FormTools`` user parameter, default ON.  Off removes the Form entry
from the strip, closes this panel, and drops the Form commands from
the command palette — Modern Display mode looks exactly as before
F19; the Forms workbench stays reachable from the stock menu.

Headless-safe core: only ``FreeCAD as App`` at module level; Qt and
FreeCADGui are imported lazily inside the UI functions, so the corpus
case can import this module under FreeCADCmd.

R-15 transaction safety: every mutating action (create, subdivide,
push/pull) runs in ONE document transaction — a failure aborts and
verify-removes anything the action created, so no half-applied cage
and no leaked object survives; a success is exactly one undo step,
the same standard as the guided panels. Convert/check is a recompute
plus a report and opens no transaction (a recompute-only transaction
adds a spurious undo step, probed). The panel remembers its form by
live document identity, not by name alone: closing the document and
opening another with a same-named form must not retarget the panel.
"""

import FreeCAD as App

import ModernDisplayRegistry as _Registry

try:
    import FreeCADGui as Gui
except Exception:
    Gui = None

PARAM_GROUP = _Registry.PARAM_GROUP
ENABLED_KEY = _Registry.toggle("form_tools")["param"]

# (panel label, Forms factory attribute).  Pipe is deliberately not
# offered: it needs a selected path object, which is a pick flow this
# panel does not guide yet (stock Forms workbench covers it).
PRIMITIVES = (
    ("Box", "create_box"),
    ("Cylinder", "create_cylinder"),
    ("Sphere", "create_sphere"),
    ("Quadball", "create_quadball"),
    ("Torus", "create_torus"),
    ("Tube", "create_tube"),
    ("Face", "create_face"),
)

# (panel label, axis index, side sign).  Push/pull moves the control
# points sitting on that extreme of the cage along the axis.
SIDES = (
    ("Top (+Z)", 2, 1),
    ("Bottom (-Z)", 2, -1),
    ("Right (+X)", 0, 1),
    ("Left (-X)", 0, -1),
    ("Back (+Y)", 1, 1),
    ("Front (-Y)", 1, -1),
)


class FormToolsError(Exception):
    """A Form-tools failure with a plain-words message."""


def _param_group():
    return App.ParamGet(PARAM_GROUP)


def form_tools_enabled():
    """F19: are the Form tools on? (D8 off-switch, default ON)."""
    try:
        return _param_group().GetBool(ENABLED_KEY, True)
    except Exception:
        return True


def set_form_tools(enabled):
    """Set the Form tools toggle and persist it (D8).  Off closes the
    guided Form panel; the strip entry and the palette section follow
    the same parameter, so Modern Display mode looks exactly as
    before F19.  The Forms workbench itself is untouched."""
    _param_group().SetBool(ENABLED_KEY, bool(enabled))
    App.saveParameter()
    if not enabled:
        try:
            hide_form_dock()
        except Exception:
            pass
    App.Console.PrintMessage(
        "ModernDisplay: form tools %s.\n" % ("ON" if enabled else "OFF")
    )
    return bool(enabled)


def is_form(obj):
    """True when ``obj`` is a Forms cage object."""
    return bool(obj is not None
                and str(getattr(obj, "FormType", "")).startswith("Forms::"))


def _require_form(obj):
    if not is_form(obj):
        raise FormToolsError(
            "not a form cage: %r — create a primitive first, or select "
            "an existing form" % (getattr(obj, "Name", obj),)
        )
    return obj


def _atomic(doc, label, action):
    """Run ``action()`` in one transaction on ``doc`` (R-15): commit
    on success (one undo step), abort + verify-remove created
    objects on failure (scrubbing the rollback set first,
    fail-closed per object), then re-raise. Validation that can
    refuse cheaply happens in the callers BEFORE this opens, so a
    refused action leaves no transaction behind."""
    before = set()
    for obj in list(doc.Objects):
        try:
            before.add(obj.Name)
        except Exception:
            pass
    doc.openTransaction(label)
    try:
        result = action()
    except BaseException:
        try:
            doc.abortTransaction()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: form rollback abort failed (%s) "
                "— verify-removing created objects anyway.\n"
                % exc)
        try:
            survivors = [obj for obj in list(doc.Objects)
                         if obj.Name not in before]
        except Exception:
            survivors = []
        for obj in reversed(survivors):
            name = obj.Name
            try:
                import ModernDisplayTimeline as _Timeline
                _Timeline.remove_from_rollback_excluded(doc, obj)
            except Exception as exc:
                App.Console.PrintWarning(
                    "ModernDisplay: form rollback kept %s — its "
                    "rollback-set scrub failed (%s). Delete it by "
                    "hand.\n" % (name, exc))
                continue
            try:
                doc.removeObject(name)
            except Exception as exc:
                App.Console.PrintWarning(
                    "ModernDisplay: form rollback could not remove "
                    "%s (%s).\n" % (name, exc))
        try:
            doc.recompute()
        except Exception:
            pass
        raise
    doc.commitTransaction()
    return result


def create_primitive(doc, kind):
    """Create a primitive cage of ``kind`` (a PRIMITIVES label) in
    ``doc`` and return it, recomputed.  Unknown kinds fail loud."""
    if doc is None:
        raise FormToolsError("no document — open or create one first")
    factory_name = dict(PRIMITIVES).get(kind)
    if factory_name is None:
        raise FormToolsError(
            "unknown primitive %r (choose one of: %s)"
            % (kind, ", ".join(label for label, _ in PRIMITIVES))
        )
    import Forms

    def _create():
        obj = getattr(Forms, factory_name)(doc)
        doc.recompute()
        return obj

    return _atomic(doc, "Modern Form create", _create)


def subdivide_form(obj):
    """Subdivide every logical cage face once and return the report.
    A parametric primitive is first detached into an editable cage
    (the stock make_editable step), so the panel flow never stalls on
    CageMode."""
    _require_form(obj)
    import Forms

    if not list(obj.ControlFaces):
        raise FormToolsError("the cage has no faces to subdivide")

    def _subdivide():
        if getattr(obj, "CageMode", "") == "Parametric":
            Forms.make_editable(obj)
        face_ids = list(range(len(obj.ControlFaces)))
        if not face_ids:
            raise FormToolsError("the cage has no faces to subdivide")
        Forms.subdivide_faces(obj, face_ids)
        obj.Document.recompute()
        return form_report(obj)

    return _atomic(obj.Document, "Modern Form subdivide", _subdivide)


def push_pull_form(obj, distance, side_label="Top (+Z)"):
    """Push/pull one side of the cage by ``distance`` mm: the control
    points on that extreme move along the axis, outward for a
    positive distance, inward for a negative one.  Returns the
    report.  Zero distance and unknown sides fail loud (D6)."""
    _require_form(obj)
    sides = dict((label, (axis, sign)) for label, axis, sign in SIDES)
    if side_label not in sides:
        raise FormToolsError(
            "unknown side %r (choose one of: %s)"
            % (side_label, ", ".join(label for label, _, _ in SIDES))
        )
    distance = float(distance)
    if distance == 0.0:
        raise FormToolsError("push/pull distance is 0 — type a distance")
    axis, sign = sides[side_label]
    points = list(obj.ControlPoints)
    if not points:
        raise FormToolsError("the cage has no control points")
    extreme = (max if sign > 0 else min)(getattr(p, "xyz"[axis])
                                          for p in points)
    moved = 0
    new_points = []
    for point in points:
        coords = [point.x, point.y, point.z]
        if abs(coords[axis] - extreme) <= 1e-6:
            coords[axis] += sign * distance
            moved += 1
        new_points.append(App.Vector(*coords))
    if not moved:
        raise FormToolsError("no control points on the %s side" % side_label)

    def _push_pull():
        obj.ControlPoints = new_points
        obj.Document.recompute()
        return form_report(obj)

    return _atomic(obj.Document, "Modern Form push/pull", _push_pull)


def form_report(obj):
    """Plain-words conversion report for a form cage: volume,
    maximum deviation, closed/valid, solid and face counts, and the
    cage's own conversion status.  Never trusts Shape alone (D6): a
    null or invalid shape is reported as such, with volume None."""
    _require_form(obj)
    shape = getattr(obj, "Shape", None)
    report = {
        "name": obj.Name,
        "status": str(getattr(obj, "ConversionStatus", "") or ""),
        "cage_faces": len(getattr(obj, "ControlFaces", []) or []),
        "control_points": len(getattr(obj, "ControlPoints", []) or []),
        "deviation": float(getattr(obj, "MaximumDeviation", 0.0) or 0.0),
        "volume": None,
        "closed": False,
        "valid": False,
        "solids": 0,
        "shape_faces": 0,
    }
    if shape is not None and not shape.isNull():
        report["valid"] = bool(shape.isValid())
        report["closed"] = bool(shape.isClosed())
        report["solids"] = len(shape.Solids)
        report["shape_faces"] = len(shape.Faces)
        if report["solids"]:
            report["volume"] = float(shape.Volume)
    return report


def convert_form(obj):
    """Convert/check: recompute the cage and return its report.  The
    cage Shape is the converted smooth BRep; this surfaces whether
    it is a real closed solid or something less, in plain words.
    R-15: no transaction — this mutates nothing the user chose, and
    a recompute-only transaction would add a spurious undo step."""
    _require_form(obj)
    obj.Document.recompute()
    return form_report(obj)


def report_text(report):
    """One status line from a form_report dict."""
    if report["volume"] is not None and report["closed"] \
            and report["valid"]:
        head = "Solid: %.1f mm3, deviation %.4f mm" % (
            report["volume"], report["deviation"])
    elif report["volume"] is not None:
        head = "Volume %.1f mm3 but not a closed valid solid" % (
            report["volume"],)
    else:
        head = "No solid yet (open or invalid cage)"
    return "%s — %s; %d cage faces, %d control points, %d BRep faces." % (
        head, report["status"] or "no conversion status",
        report["cage_faces"], report["control_points"],
        report["shape_faces"])


# ---------------------------------------------------------------------------
# Guided panel (dock; Qt imported lazily)
# ---------------------------------------------------------------------------

_FORM_DOCK_OBJECT_NAME = "ModernFormDock"
_FORM_DOCK_TITLE = "Modern Form"
_PANEL = None


def _qt():
    from PySide import QtCore, QtWidgets

    return QtWidgets, QtCore


class FormPanel(object):
    """The guided Form panel widget (built lazily; see build())."""

    def __init__(self):
        self._widget = None
        self._status = None
        self._primitive = None
        self._distance = None
        self._side = None
        self._current_name = None
        # R-15: the live document the remembered form belongs to.
        # Name alone would retarget the panel at a same-named form
        # in a different document after a close/reopen.
        self._current_doc = None

    def build(self):
        QtWidgets, QtCore = _qt()
        if self._widget is not None:
            return self._widget
        widget = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(widget)
        layout.setContentsMargins(6, 6, 6, 6)
        intro = QtWidgets.QLabel(
            "Sculpt a smooth form: create a primitive cage, subdivide "
            "it, push/pull a side, then convert/check the solid. "
            "Finer cage tools (crease, bridge, weld, match) are not "
            "yet guided — use Edit cage in canvas for those.", widget)
        intro.setWordWrap(True)
        layout.addWidget(intro)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Primitive:", widget))
        self._primitive = QtWidgets.QComboBox(widget)
        self._primitive.setObjectName("ModernForm_Primitive")
        for label, _factory in PRIMITIVES:
            self._primitive.addItem(label)
        row.addWidget(self._primitive, 1)
        create = QtWidgets.QPushButton("Create", widget)
        create.setObjectName("ModernForm_Create")
        create.setToolTip("Create the primitive cage in the active "
                          "document")
        create.clicked.connect(lambda _c=False: self._on_create())
        row.addWidget(create)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        subdivide = QtWidgets.QPushButton("Subdivide", widget)
        subdivide.setObjectName("ModernForm_Subdivide")
        subdivide.setToolTip("Subdivide every cage face once (a "
                             "parametric primitive becomes editable)")
        subdivide.clicked.connect(lambda _c=False: self._on_subdivide())
        row.addWidget(subdivide)
        edit = QtWidgets.QPushButton("Edit cage in canvas", widget)
        edit.setObjectName("ModernForm_EditCage")
        edit.setToolTip("Hand the form to the Forms workbench edit "
                        "session (drag control points, crease, "
                        "bridge, weld, match)")
        edit.clicked.connect(lambda _c=False: self._on_edit_cage())
        row.addWidget(edit)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        row.addWidget(QtWidgets.QLabel("Push/pull:", widget))
        self._side = QtWidgets.QComboBox(widget)
        self._side.setObjectName("ModernForm_Side")
        for label, _axis, _sign in SIDES:
            self._side.addItem(label)
        row.addWidget(self._side, 1)
        self._distance = QtWidgets.QDoubleSpinBox(widget)
        self._distance.setObjectName("ModernForm_Distance")
        self._distance.setRange(-1000.0, 1000.0)
        self._distance.setDecimals(2)
        self._distance.setValue(5.0)
        self._distance.setSuffix(" mm")
        row.addWidget(self._distance)
        pull = QtWidgets.QPushButton("Push/pull", widget)
        pull.setObjectName("ModernForm_PushPull")
        pull.setToolTip("Move that side's control points by the "
                        "distance (positive pulls out, negative "
                        "pushes in)")
        pull.clicked.connect(lambda _c=False: self._on_push_pull())
        row.addWidget(pull)
        layout.addLayout(row)

        row = QtWidgets.QHBoxLayout()
        convert = QtWidgets.QPushButton("Convert / check solid", widget)
        convert.setObjectName("ModernForm_Convert")
        convert.setToolTip("Recompute and report the converted smooth "
                           "solid (volume, deviation, closed)")
        convert.clicked.connect(lambda _c=False: self._on_convert())
        row.addWidget(convert)
        row.addStretch(1)
        layout.addLayout(row)

        self._status = QtWidgets.QLabel(
            "No form yet — create a primitive.", widget)
        self._status.setObjectName("ModernForm_Status")
        self._status.setWordWrap(True)
        layout.addWidget(self._status)
        layout.addStretch(1)
        self._widget = widget
        return widget

    # -- helpers -----------------------------------------------------

    def _set_status(self, text):
        if self._status is not None:
            import ModernDisplayPanelBase as _PanelBase
            self._status.setText(_PanelBase.plain_user_text(text))

    def current_form(self):
        """The form the panel acts on: the panel's last created form
        when it still exists, else a single selected form."""
        doc = App.ActiveDocument
        if doc is not None and self._current_name \
                and self._current_doc is doc:
            obj = doc.getObject(self._current_name)
            if is_form(obj):
                return obj
        if self._current_doc is not None and \
                not any(d is self._current_doc
                        for d in App.listDocuments().values()):
            # The remembered document closed: forget the form
            # rather than resolving its name in a new document.
            self._current_doc = None
            self._current_name = None
        if Gui is not None:
            try:
                selected = [o for o in Gui.Selection.getSelection()
                            if is_form(o)]
                if len(selected) == 1:
                    return selected[0]
            except Exception:
                pass
        return None

    def _act(self, action):
        # R-15: a form action opens a transaction; transactions do
        # not nest, so acting over an open guided panel would
        # commit the panel's uncommitted feature. Refuse plainly.
        try:
            import ModernDisplayPanelBase as _PanelBase
            panel_open = _PanelBase.guided_task_panel_open()
        except Exception:
            panel_open = False
        if panel_open:
            self._set_status(
                "Form: close the open feature panel first — form "
                "actions cannot run over its uncommitted work.")
            return None
        try:
            report = action()
        except Exception as exc:
            self._set_status("Form: %s" % exc)
            App.Console.PrintWarning("ModernDisplay: form %s\n" % exc)
            return None
        self._set_status(report_text(report))
        return report

    # -- actions -----------------------------------------------------

    def _on_create(self):
        def action():
            obj = create_primitive(App.ActiveDocument,
                                   self._primitive.currentText())
            self._current_name = obj.Name
            self._current_doc = obj.Document
            if Gui is not None:
                try:
                    Gui.Selection.clearSelection()
                    Gui.Selection.addSelection(obj)
                except Exception:
                    pass
            return form_report(obj)

        self._act(action)

    def _on_subdivide(self):
        self._act(lambda: subdivide_form(self.current_form()))

    def _on_push_pull(self):
        self._act(lambda: push_pull_form(
            self.current_form(), self._distance.value(),
            self._side.currentText()))

    def _on_convert(self):
        self._act(lambda: convert_form(self.current_form()))

    def _on_edit_cage(self):
        obj = self.current_form()
        if obj is None:
            self._set_status(
                "Form: no form to edit — create a primitive first.")
            return
        try:
            # The edit session lives in the Forms workbench; loading
            # it registers Forms_Edit.  This is the not-yet-guided
            # handoff, stated in the panel intro.
            if "Forms_Edit" not in Gui.listCommands():
                Gui.activateWorkbench("FormsWorkbench")
            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(obj)
            Gui.runCommand("Forms_Edit")
            self._set_status(
                "Editing %s in the canvas; finish there, then "
                "Convert / check here." % obj.Label)
        except Exception as exc:
            self._set_status("Form: could not open cage edit (%s)" % exc)

    def refresh(self):
        obj = self.current_form()
        if obj is not None:
            self._set_status(report_text(form_report(obj)))


def form_panel():
    global _PANEL
    if _PANEL is None:
        _PANEL = FormPanel()
    return _PANEL


def form_dock():
    if Gui is None:
        return None
    QtWidgets, _QtCore = _qt()
    main = Gui.getMainWindow()
    if main is None:
        return None
    return main.findChild(QtWidgets.QDockWidget, _FORM_DOCK_OBJECT_NAME)


def ensure_form_dock():
    """Create (or raise) the bottom Form dock, tabbed with the
    timeline strip when it exists.  Returns the dock or None.
    Refuses (returns None) while the Form tools toggle is off."""
    if Gui is None or not form_tools_enabled():
        return None
    QtWidgets, QtCore = _qt()
    main = Gui.getMainWindow()
    if main is None:
        return None
    dock = form_dock()
    if dock is None:
        dock = QtWidgets.QDockWidget(_FORM_DOCK_TITLE, main)
        dock.setObjectName(_FORM_DOCK_OBJECT_NAME)
        dock.setAllowedAreas(QtCore.Qt.BottomDockWidgetArea)
        dock.setWidget(form_panel().build())
        main.addDockWidget(QtCore.Qt.BottomDockWidgetArea, dock)
        timeline = main.findChild(QtWidgets.QDockWidget,
                                  "ModernTimeline")
        if timeline is not None:
            main.tabifyDockWidget(timeline, dock)
    dock.show()
    dock.raise_()
    form_panel().refresh()
    # UI-8: in the modern chrome the Form panel docks at the
    # right edge like the guided panels (call-time import,
    # same Mod, Gui layer); chrome or placement switch off
    # leaves the bottom dock exactly as before.
    try:
        import ModernDisplayChrome as _Chrome

        if _Chrome.chrome_is_applied() \
                and _Chrome.panel_placement_enabled():
            _Chrome.apply_form_placement()
    except Exception:
        pass
    return dock


def hide_form_dock():
    """Close the Form dock (used by the D8 off-switch)."""
    dock = form_dock()
    if dock is not None:
        dock.close()


class FormCommand(object):
    """Modern_Form — open / raise the guided Form panel."""

    def GetResources(self):
        return {
            "MenuText": "Form",
            "ToolTip": "Sculpt a smooth form: primitive cage, "
                       "subdivide, push/pull, convert to a solid",
        }

    def IsActive(self):
        return form_tools_enabled()

    def Activated(self):
        ensure_form_dock()
