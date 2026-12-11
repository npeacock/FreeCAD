# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay task strip (plan A4.1 + A4.2) — Gui-layer Python only.

A thin dock strip with one button per task (Sketch / Solid / Part /
Surface).  Each button activates the owning workbench — the SAME
mechanism the selection-driven switch already uses, so the ribbon tab
follows.  Honest label, in the dock title and in the strip itself:
this is a TASK STRIP, NOT true task tabs.  It does not change the
ribbon tab bar, does not fork Ribbon, and does not fake a workbench
(no duplicate registrations — the buttons activate real workbenches).

A4.2 switch-cost measurement: ``activate_task`` times the activation
and logs it; ``measure_switch_cost`` times a round trip.  Redundant
activations are avoided two ways: a click on the already-active task
is a no-op (no workbench activation at all), and the click is skipped
while the selection observer is mid-switch (its re-entrancy guard,
extended to the strip — see ModernDisplayCmd._SELECTION_OBSERVER).
The strip's checked button tracks the ACTIVE workbench on a 500 ms
poll (same pattern as the timeline strip: no stable Python signal
exists for workbench switches), so a selection-driven switch updates
the strip too.

Like the timeline strip (E2), the dock is re-created and placed on
every workbench activation: a runtime-added dock is NOT restored by
Qt on a fresh launch, so re-creation IS the persistence mechanism.

GAP-5 Clarify affordance: a persistent "Clarify" button sits in the
strip next to the task buttons.  ``Std_ClarifySelection`` picks at the
current cursor position, but clicking the button moves the cursor onto
the button itself -- so a hover tracker records the last cursor
position over 3D geometry (gated on a non-empty preselection, so the
recorded point is over real geometry, not the mouse path out of the
view).  Clicking Clarify moves the cursor back to that point and runs
the command, so the pick list appears where the user was hovering --
no Tools menu, no long-press to remember.

Piece 8 (Modern mode shell): a second row under the task row carries
the guided commands in Modern sections — Solid (Extrude / Revolve /
Pocket / Hole / Fillet / Chamfer), Sketch (New sketch) — so the whole
core model loop runs from the strip with no workbench menu at all.
Construct (offset plane) is live since P11;
Modify (split body) is live since P12 — no
reservations remain in the guided set.  The strip is still a strip, not true tabs (Q5).
"""

import time

import FreeCAD as App
import ModernDisplayCmd

STRIP_DOCK_OBJECT_NAME = "ModernTaskStripDock"
STRIP_DOCK_TITLE = "Modern Task Strip — task strip, not true tabs"

# (button label, owning workbench class name).  Order is the Modern
# first-hour order: sketch first, then solid, then Part primitives,
# then Surface.
TASKS = (
    ("Sketch", "SketcherWorkbench"),
    ("Solid", "PartDesignWorkbench"),
    ("Part", "PartWorkbench"),
    ("Surface", "SurfaceWorkbench"),
)

# Piece 8: the guided commands in Modern sections.  (section label,
# ((button label, command or None), ...)) — None is a RESERVED
# (disabled) slot for a later piece, shown, not faked.  Order is the
# Modern first-hour order inside Solid; Sketch holds the one sketch
# action the loop needs; Construct / Modify are P11/P12.
COMMAND_SECTIONS = (
    ("Solid", (("Extrude", "Modern_Extrude"),
               ("Revolve", "Modern_Revolve"),
               ("Pocket", "Modern_Pocket"),
               ("Hole", "Modern_Hole"),
               ("Fillet", "Modern_Fillet"),
               ("Chamfer", "Modern_Chamfer"),
               ("Shell", "Modern_Shell"))),
    ("Sketch", (("New sketch", "Sketcher_NewSketch"),)),
    ("Construct", (("Offset plane", "Modern_OffsetPlane"),)),
    ("Modify", (("Split Body", "Modern_SplitBody"),)),
    ("Form", (("Form", "Modern_Form"),)),
    ("History", (("Versions", "Modern_Versions"),)),
    ("Automation", (("Macros", "Modern_Macros"),)),
)

# Commands whose owning workbench must be loaded before they can run
# (stock commands register on workbench activation; the Modern_*
# commands are registered by this workbench itself).
_WORKBENCH_FOR_COMMAND = {
    "Sketcher_NewSketch": "SketcherWorkbench",
}


def strip_commands():
    """The Piece 8 command sections (see COMMAND_SECTIONS)."""
    return COMMAND_SECTIONS


def _run_strip_command(command):
    """Run a strip command button's command (Piece 8).  A command
    that is not registered yet (a stock command whose workbench
    never loaded) loads its workbench first, then runs.  A guided
    command that refuses because a panel is already open just
    warns — the strip never stacks a second panel."""
    try:
        import FreeCADGui as Gui

        if command not in Gui.listCommands():
            wb = _WORKBENCH_FOR_COMMAND.get(command)
            if wb is not None:
                Gui.activateWorkbench(wb)
        Gui.runCommand(command)
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: task strip could not run %r (%s)\n"
            % (command, exc)
        )

_TASK_STRIP = None
_DOCK = None

# GAP-5: last global cursor position over 3D geometry, and the tracker
# that records it.  The tracker is installed on the active 3D viewer's
# widget; it only records when the hover preselection is non-empty, so
# the point is over real geometry.
_LAST_HOVER_GLOBAL = {"pos": None}
_HOVER_TRACKER = None


def _has_preselection():
    """True when the hover preselection names an object (getPreselection
    is truthy even when empty -- test for a non-empty string)."""
    try:
        import FreeCADGui as Gui

        pre = Gui.Selection.getPreselection()
        if not pre:
            return False
        obj = getattr(pre, "ObjectName", "") or ""
        subs = getattr(pre, "SubElementNames", []) or []
        return bool(obj) or any(bool(s) for s in subs)
    except Exception:
        return False


class _HoverTracker:
    """QObject event filter recording the last cursor position over a
    3D viewer, gated on a non-empty hover preselection.  Subclassed
    from QObject in __init__ via a helper so the class stays importable
    without Qt at module load (the strip is only built in the GUI)."""

    def __init__(self):
        from PySide import QtCore

        class _Filter(QtCore.QObject):
            def eventFilter(self, obj, event):
                if event.type() == QtCore.QEvent.MouseMove:
                    if _has_preselection():
                        from PySide import QtGui

                        _LAST_HOVER_GLOBAL["pos"] = QtGui.QCursor.pos()
                return False

        self._filter = _Filter()

    def qobject(self):
        return self._filter


def _install_hover_tracker():
    """Install the hover tracker application-wide.  Mouse moves over the
    3D view are delivered to the inner GL widget, not the viewer, so a
    filter on the viewer never sees them; the application filter sees
    every move, and the preselection gate (below) keeps only moves over
    3D geometry.  Safe to call repeatedly (installs once)."""
    global _HOVER_TRACKER
    try:
        from PySide import QtWidgets

        app = QtWidgets.QApplication.instance()
        if app is None:
            return False
        if _HOVER_TRACKER is None:
            _HOVER_TRACKER = _HoverTracker()
        # QObject.installEventFilter is idempotent for the same filter.
        app.installEventFilter(_HOVER_TRACKER.qobject())
        return True
    except Exception:
        return False


def _on_clarify_clicked():
    """Run Std_ClarifySelection at the last hover point over geometry.
    Restores the cursor there first (the click moved it onto the
    button, and Clarify picks at the cursor)."""
    try:
        import FreeCADGui as Gui
        from PySide import QtGui

        pos = _LAST_HOVER_GLOBAL["pos"]
        if pos is not None:
            QtGui.QCursor.setPos(pos)
        Gui.runCommand("Std_ClarifySelection")
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: Clarify failed (%s)\n" % (exc,)
        )


def task_for_workbench(workbench_name):
    """Button label for a workbench class name, or None."""
    for label, wb in TASKS:
        if wb == workbench_name:
            return label
    return None


def workbench_for_task(label):
    """Workbench class name for a button label, or None."""
    for task_label, wb in TASKS:
        if task_label == label:
            return wb
    return None


def _active_workbench_name():
    import ModernDisplayCmd

    return ModernDisplayCmd._active_workbench_name()


def _observer_busy():
    """True while the selection-driven switch is mid-activation — the
    observer's re-entrancy guard, read by the strip so a strip click
    cannot interleave with a selection switch."""
    try:
        import ModernDisplayCmd

        observer = ModernDisplayCmd._SELECTION_OBSERVER
        return bool(observer is not None and observer._busy)
    except Exception:
        return False


def activate_task(label):
    """Activate the workbench owning ``label``.  Returns a dict with
    the outcome and, when a switch happened, its cost in ms (A4.2).
    A click on the already-active task, or during a selection switch,
    does NOT activate anything."""
    target = workbench_for_task(label)
    if target is None:
        raise ValueError("unknown task: %r" % label)
    import FreeCADGui as Gui

    current = _active_workbench_name()
    if current == target:
        return {"task": label, "target": target, "switched": False,
                "ms": 0.0, "reason": "already active"}
    if _observer_busy():
        return {"task": label, "target": target, "switched": False,
                "ms": 0.0, "reason": "selection switch in progress"}
    if target not in Gui.listWorkbenches():
        raise RuntimeError(
            "workbench %s (task %r) is not installed" % (target, label)
        )
    started = time.perf_counter()
    Gui.activateWorkbench(target)
    elapsed_ms = (time.perf_counter() - started) * 1000.0
    App.Console.PrintMessage(
        "ModernDisplay: task strip %r -> %s in %.0f ms.\n"
        % (label, target, elapsed_ms)
    )
    return {"task": label, "target": target, "switched": True,
            "ms": elapsed_ms, "reason": None}


def measure_switch_cost(target_workbench):
    """A4.2: time one workbench switch (current -> target) and the
    switch back, returning both costs in ms.  The caller owns the
    before/after state; this only measures."""
    import FreeCADGui as Gui

    before = _active_workbench_name()
    if before == target_workbench:
        return {"from": before, "to": target_workbench,
                "ms_out": 0.0, "ms_back": 0.0,
                "note": "already on target; no switch timed"}
    started = time.perf_counter()
    Gui.activateWorkbench(target_workbench)
    ms_out = (time.perf_counter() - started) * 1000.0
    started = time.perf_counter()
    Gui.activateWorkbench(before)
    ms_back = (time.perf_counter() - started) * 1000.0
    App.Console.PrintMessage(
        "ModernDisplay: switch cost %s -> %s %.0f ms, back %.0f ms.\n"
        % (before, target_workbench, ms_out, ms_back)
    )
    return {"from": before, "to": target_workbench,
            "ms_out": ms_out, "ms_back": ms_back}


# --- widget / dock (Qt; only constructed from the GUI) ----------------------

class TaskStrip:
    """The strip widget + its 500 ms active-task poll.  Buttons are
    checkable; the checked one is the active workbench's task."""

    def __init__(self):
        from PySide import QtCore, QtWidgets

        import ModernDisplayCmd

        self._buttons = {}
        self.widget = QtWidgets.QWidget()
        # Piece 8: the widget is now two rows — the task row, then
        # the guided-command row.  ``layout`` stays the task row so
        # the code below is unchanged.
        outer = QtWidgets.QVBoxLayout(self.widget)
        outer.setContentsMargins(6, 2, 6, 2)
        layout = QtWidgets.QHBoxLayout()
        outer.addLayout(layout)
        label = QtWidgets.QLabel("Tasks:", self.widget)
        layout.addWidget(label)
        for task_label, _wb in TASKS:
            button = QtWidgets.QPushButton(task_label, self.widget)
            button.setCheckable(True)
            # S14b: text + workbench icon.
            _wicon = ModernDisplayCmd.modern_workbench_icon(_wb)
            if _wicon is not None:
                button.setIcon(_wicon)
            button.setToolTip(
                "Switch to the %s task (activates the %s workbench; "
                "the ribbon tab follows).  This strip switches "
                "workbenches — it is not a true tab bar."
                % (task_label, workbench_for_task(task_label))
            )
            # Default-arg binding: the loop variable must not leak.
            button.clicked.connect(
                lambda _checked=False, label=task_label:
                    self._on_task_clicked(label)
            )
            layout.addWidget(button)
            self._buttons[task_label] = button
        layout.addStretch(1)
        # GAP-5: persistent Clarify affordance.  Clicking it runs
        # Std_ClarifySelection at the last hover point over geometry
        # (see _on_clarify_clicked); no Tools menu needed.
        # S14b: label + icon from the command it runs
        # ("Clarify Selection").
        _clarify_label = ModernDisplayCmd.modern_command_label(
            "Std_ClarifySelection") or "Clarify"
        clarify = QtWidgets.QPushButton(_clarify_label, self.widget)
        clarify.setObjectName("ModernClarifyButton")
        _clarify_icon = ModernDisplayCmd.modern_command_icon(
            "Std_ClarifySelection")
        if _clarify_icon is not None:
            clarify.setIcon(_clarify_icon)
        clarify.setToolTip(
            "Show the pick list for the geometry under the cursor "
            "(overlapping or obstructed elements).  Hover over the "
            "geometry first, then click here -- the list appears "
            "where you were hovering."
        )
        clarify.clicked.connect(lambda _checked=False: _on_clarify_clicked())
        layout.addWidget(clarify)
        self._clarify_button = clarify
        note = QtWidgets.QLabel(
            "Task strip, not true tabs — each button activates a "
            "workbench.", self.widget,
        )
        layout.addWidget(note)
        self._build_command_row(outer)
        self._timer = QtCore.QTimer(self.widget)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._refresh_checked)
        self._timer.start()
        self._last_active = None
        self._refresh_checked()

    def _build_command_row(self, outer):
        """Piece 8: the guided-command sections under the task row
        (Solid / Sketch / Construct / Modify / History).  Solid runs
        the six
        guided commands; Sketch starts a new sketch; Construct
        runs the offset plane (P11); Modify runs the split
        body (P12).  Command buttons run their command
        directly — no workbench menu is involved in the core loop."""
        from PySide import QtWidgets

        import ModernDisplayCmd

        row = QtWidgets.QHBoxLayout()
        self._command_buttons = {}
        self._section_labels = {}
        for section, commands in COMMAND_SECTIONS:
            _label = QtWidgets.QLabel(section + ":", self.widget)
            row.addWidget(_label)
            self._section_labels[section] = _label
            for label, command in commands:
                # S14b: label + icon from the command the button
                # runs (menu name minus the trailing ellipsis); the
                # hardcoded label is the fallback when the command
                # is not registered yet.
                _text = (ModernDisplayCmd.modern_command_label(command)
                         if command is not None else None) or label
                button = QtWidgets.QPushButton(_text, self.widget)
                if command is None:
                    button.setEnabled(False)
                    button.setObjectName(
                        "ModernStrip_Reserved_" + label.replace(" ", "")
                        .replace("(", "").replace(")", ""))
                    piece = "P11" if "P11" in label else "P12"
                    button.setToolTip(
                        "Reserved for Piece %s — not built yet."
                        % piece[1:])
                else:
                    button.setObjectName("ModernStrip_" + command)
                    # S14b: icon from the command the button runs.
                    _cicon = ModernDisplayCmd.modern_command_icon(command)
                    if _cicon is not None:
                        button.setIcon(_cicon)
                    if command.startswith("Modern_"):
                        button.setToolTip(
                            "Run %s — the guided panel (no workbench "
                            "menu)." % command)
                    else:
                        button.setToolTip(
                            "Start a new sketch (stock Sketcher "
                            "new-sketch flow).")
                    # Default-arg binding: the loop variable must not
                    # leak (same pattern as the task buttons).
                    button.clicked.connect(
                        lambda _checked=False, cmd=command:
                            _run_strip_command(cmd)
                    )
                    # F18: the button is also a drag source — drag
                    # it onto the S-key quick bar to add the command
                    # to the bar's set. A plain click still runs it.
                    try:
                        import ModernDisplayQuickBar as _QuickBar

                        _QuickBar.install_strip_drag(button, command)
                    except Exception:
                        pass
                row.addWidget(button)
                self._command_buttons[command or label] = button
        # F6b: Instant3D drag-face editing toggle (D8 off-switch,
        # default ON, persisted as a user parameter). Checked means
        # dragging a committed feature's face resizes it live;
        # unchecked restores panel-only editing (a face click then
        # selects only).
        _toggle = QtWidgets.QPushButton("Instant3D", self.widget)
        _toggle.setCheckable(True)
        _toggle.setObjectName("ModernStrip_Instant3D")
        _toggle.setToolTip(
            "Drag-face editing: dragging a committed feature's face "
            "resizes it live (1 mm snap); dragging past zero flips "
            "it between extrude and cut. Off restores panel-only "
            "editing."
        )
        try:
            _toggle.setChecked(ModernDisplayCmd.instant3d_enabled())
        except Exception:
            _toggle.setChecked(True)
        _toggle.clicked.connect(
            lambda _checked=False: self._on_instant3d_clicked()
        )
        row.addWidget(_toggle)
        self._instant3d_button = _toggle
        # F13: Delete guard toggle (D8 off-switch, default ON,
        # persisted as a user parameter). Checked means deleting a
        # Body that other features depend on warns first (Remove /
        # Delete Anyway / Cancel); unchecked restores the stock
        # silent delete.
        _guard = QtWidgets.QPushButton("Delete guard", self.widget)
        _guard.setCheckable(True)
        _guard.setObjectName("ModernStrip_DeleteGuard")
        _guard.setToolTip(
            "Delete protection: deleting a Body that other features "
            "depend on warns first (Remove / Delete Anyway / Cancel). "
            "Off restores the stock silent delete."
        )
        try:
            _guard.setChecked(ModernDisplayCmd.delete_guard_enabled())
        except Exception:
            _guard.setChecked(True)
        _guard.clicked.connect(
            lambda _checked=False: self._on_delete_guard_clicked()
        )
        row.addWidget(_guard)
        self._delete_guard_button = _guard
        # F14: tree double-click routing toggle (D8 off-switch, default
        # ON, persisted as a user parameter). Checked means double-
        # clicking a guidable feature in the tree opens its guided edit
        # panel; unchecked restores the stock dialog.
        _tdc = QtWidgets.QPushButton("Tree double-click", self.widget)
        _tdc.setCheckable(True)
        _tdc.setObjectName("ModernStrip_TreeDoubleClick")
        _tdc.setToolTip(
            "Tree double-click: double-clicking a feature in the tree "
            "opens its guided edit panel. "
            "Off restores the stock dialog."
        )
        try:
            _tdc.setChecked(
                ModernDisplayCmd.tree_double_click_guided_edit_enabled()
            )
        except Exception:
            _tdc.setChecked(True)
        _tdc.clicked.connect(
            lambda _checked=False: self._on_tree_double_click_clicked()
        )
        row.addWidget(_tdc)
        self._tree_double_click_button = _tdc
        # F15: Versions panel toggle (D8 off-switch, default ON,
        # persisted as a user parameter). Checked means the History
        # section's Versions button is shown; unchecked hides it and
        # closes the Versions dock, restoring the pre-F15 strip.
        _ver = QtWidgets.QPushButton("Versions", self.widget)
        _ver.setCheckable(True)
        _ver.setObjectName("ModernStrip_VersionsPanel")
        _ver.setToolTip(
            "Versions panel: local version history of the open "
            "document, from git. Off hides the Versions button and "
            "closes the panel."
        )
        try:
            _ver.setChecked(ModernDisplayCmd.versions_enabled())
        except Exception:
            _ver.setChecked(True)
        _ver.clicked.connect(
            lambda _checked=False: self._on_versions_panel_clicked()
        )
        row.addWidget(_ver)
        self._versions_panel_button = _ver
        # F16: Macros panel toggle (D8 off-switch, default ON,
        # persisted as a user parameter). Checked means the Automation
        # section's Macros button is shown; unchecked hides it and
        # closes the Macros dock, restoring the pre-F16 strip.
        _mac = QtWidgets.QPushButton("Macros", self.widget)
        _mac.setCheckable(True)
        _mac.setObjectName("ModernStrip_MacrosPanel")
        _mac.setToolTip(
            "Macros panel: record guided-panel steps as a named "
            "macro and replay them. Off hides the Macros button and "
            "closes the panel (and stops any recording)."
        )
        try:
            _mac.setChecked(ModernDisplayCmd.macros_enabled())
        except Exception:
            _mac.setChecked(True)
        _mac.clicked.connect(
            lambda _checked=False: self._on_macros_panel_clicked()
        )
        row.addWidget(_mac)
        self._macros_panel_button = _mac
        # F18: S-key quick bar toggle (D8 off-switch, default ON,
        # persisted as a user parameter). Checked means S pops the
        # quick command bar at the cursor (feature set, or the
        # sketch set while a sketch is in edit) and D raises the
        # confirmation check; unchecked restores S and D exactly
        # as they were before F18.
        _qb = QtWidgets.QPushButton("S-key quick bar", self.widget)
        _qb.setCheckable(True)
        _qb.setObjectName("ModernStrip_QuickBar")
        _qb.setToolTip(
            "S-key quick bar: press S for a small bar of your "
            "commands at the cursor (drag strip buttons onto it to "
            "customise; a different set shows while sketching), "
            "and D for the confirmation check at the cursor. "
            "Off restores S and D exactly as before."
        )
        try:
            _qb.setChecked(ModernDisplayCmd.quick_bar_enabled())
        except Exception:
            _qb.setChecked(True)
        _qb.clicked.connect(
            lambda _checked=False: self._on_quick_bar_clicked()
        )
        row.addWidget(_qb)
        self._quick_bar_button = _qb
        # F19: Form tools toggle (D8 off-switch, default ON,
        # persisted as a user parameter). Checked means the Form
        # section above is shown and the guided Form panel opens
        # from it; unchecked hides the section, closes the panel,
        # and drops the Form commands from the palette, restoring
        # the pre-F19 strip exactly.
        _form = QtWidgets.QPushButton("Form tools", self.widget)
        _form.setCheckable(True)
        _form.setObjectName("ModernStrip_FormTools")
        _form.setToolTip(
            "Form tools: sculpt a smooth form from the strip "
            "(primitive cage, subdivide, push/pull, convert to a "
            "solid). Off hides the Form entry and panel; the Forms "
            "workbench stays in the stock workbench menu."
        )
        try:
            _form.setChecked(ModernDisplayCmd.form_tools_enabled())
        except Exception:
            _form.setChecked(True)
        _form.clicked.connect(
            lambda _checked=False: self._on_form_tools_clicked()
        )
        row.addWidget(_form)
        self._form_tools_button = _form
        row.addStretch(1)
        outer.addLayout(row)

    def _on_task_clicked(self, label):
        try:
            activate_task(label)
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: task strip could not switch to %r "
                "(%s)\n" % (label, exc)
            )
        self._refresh_checked()

    def _on_instant3d_clicked(self):
        try:
            ModernDisplayCmd.set_instant3d(
                self._instant3d_button.isChecked()
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: Instant3D toggle failed (%s)\n" % (exc,)
            )
        self._refresh_checked()

    def _on_delete_guard_clicked(self):
        try:
            ModernDisplayCmd.set_delete_guard(
                self._delete_guard_button.isChecked()
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: Delete guard toggle failed (%s)\n" % (exc,)
            )
        self._refresh_checked()

    def _on_tree_double_click_clicked(self):
        try:
            ModernDisplayCmd.set_tree_double_click_guided_edit(
                self._tree_double_click_button.isChecked()
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: Tree double-click toggle failed (%s)\n"
                % (exc,)
            )
        self._refresh_checked()

    def _on_versions_panel_clicked(self):
        try:
            ModernDisplayCmd.set_versions_panel(
                self._versions_panel_button.isChecked()
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: Versions panel toggle failed (%s)\n"
                % (exc,)
            )
        self._refresh_checked()

    def _on_macros_panel_clicked(self):
        try:
            ModernDisplayCmd.set_macros_panel(
                self._macros_panel_button.isChecked()
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: Macros panel toggle failed (%s)\n"
                % (exc,)
            )
        self._refresh_checked()

    def _on_quick_bar_clicked(self):
        try:
            ModernDisplayCmd.set_quick_bar(
                self._quick_bar_button.isChecked()
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: S-key quick bar toggle failed (%s)\n"
                % (exc,)
            )
        self._refresh_checked()

    def _on_form_tools_clicked(self):
        try:
            ModernDisplayCmd.set_form_tools(
                self._form_tools_button.isChecked()
            )
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: Form tools toggle failed (%s)\n" % (exc,)
            )
        self._refresh_checked()

    def _refresh_checked(self):
        try:
            active = _active_workbench_name()
        except Exception:
            return
        # F6b: keep the Instant3D toggle in sync with the
        # persisted parameter (it can change without a strip click —
        # e.g. a probe toggling it). Runs on every tick, before the
        # workbench early-return below.
        try:
            _btn = getattr(self, "_instant3d_button", None)
            if _btn is not None:
                _btn.setChecked(ModernDisplayCmd.instant3d_enabled())
        except Exception:
            pass
        # F13: keep the Delete guard toggle in sync with the
        # persisted parameter (same pattern as Instant3D above).
        try:
            _guard = getattr(self, "_delete_guard_button", None)
            if _guard is not None:
                _guard.setChecked(
                    ModernDisplayCmd.delete_guard_enabled())
        except Exception:
            pass
        # F14: keep the tree double-click toggle in sync with the
        # persisted parameter (same pattern as the delete guard above).
        try:
            _tdc = getattr(self, "_tree_double_click_button", None)
            if _tdc is not None:
                _tdc.setChecked(
                    ModernDisplayCmd
                    .tree_double_click_guided_edit_enabled())
        except Exception:
            pass
        # F15: keep the Versions toggle in sync, and hide the History
        # section (button + label) when the panel is off (D8).
        try:
            _on = ModernDisplayCmd.versions_enabled()
            _vbtn = getattr(self, "_versions_panel_button", None)
            if _vbtn is not None:
                _vbtn.setChecked(_on)
            _cmd_btn = self._command_buttons.get("Modern_Versions")
            if _cmd_btn is not None:
                _cmd_btn.setVisible(_on)
            _lbl = getattr(self, "_section_labels", {}).get("History")
            if _lbl is not None:
                _lbl.setVisible(_on)
        except Exception:
            pass
        # F16: keep the Macros toggle in sync, and hide the Automation
        # section (button + label) when the panel is off (D8).
        try:
            _on = ModernDisplayCmd.macros_enabled()
            _mbtn = getattr(self, "_macros_panel_button", None)
            if _mbtn is not None:
                _mbtn.setChecked(_on)
            _cmd_btn = self._command_buttons.get("Modern_Macros")
            if _cmd_btn is not None:
                _cmd_btn.setVisible(_on)
            _lbl = getattr(self, "_section_labels", {}).get("Automation")
            if _lbl is not None:
                _lbl.setVisible(_on)
        except Exception:
            pass
        # F18: keep the S-key quick bar toggle in sync with the
        # persisted parameter (same pattern as the toggles above).
        try:
            _qbtn = getattr(self, "_quick_bar_button", None)
            if _qbtn is not None:
                _qbtn.setChecked(ModernDisplayCmd.quick_bar_enabled())
        except Exception:
            pass
        # F19: keep the Form tools toggle in sync, and hide the Form
        # section (button + label) when the tools are off (D8).
        try:
            _on = ModernDisplayCmd.form_tools_enabled()
            _fbtn = getattr(self, "_form_tools_button", None)
            if _fbtn is not None:
                _fbtn.setChecked(_on)
            _cmd_btn = self._command_buttons.get("Modern_Form")
            if _cmd_btn is not None:
                _cmd_btn.setVisible(_on)
            _lbl = getattr(self, "_section_labels", {}).get("Form")
            if _lbl is not None:
                _lbl.setVisible(_on)
        except Exception:
            pass
        if active == self._last_active:
            return
        self._last_active = active
        current_task = task_for_workbench(active)
        for label, button in self._buttons.items():
            button.setChecked(label == current_task)


def ensure_task_strip_dock():
    """Re-create (if needed) and place the task strip dock at the top
    of the main window, and show it.  Called on every workbench
    activation and from the menu command (E2 pattern: a runtime-added
    dock is not restored by Qt, so re-creation is the persistence
    mechanism).  Returns the QDockWidget, or None with no GUI."""
    global _TASK_STRIP, _DOCK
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
        strip = TaskStrip()
        _TASK_STRIP = strip
        dock = QtWidgets.QDockWidget(STRIP_DOCK_TITLE, mw)
        dock.setObjectName(STRIP_DOCK_OBJECT_NAME)
        dock.setWidget(strip.widget)
        dock.setAllowedAreas(
            QtCore.Qt.TopDockWidgetArea | QtCore.Qt.BottomDockWidgetArea
        )
        mw.addDockWidget(QtCore.Qt.TopDockWidgetArea, dock)
        _DOCK = dock
        App.Console.PrintMessage(
            "ModernDisplay: task strip created (top dock).\n"
        )
    else:
        _DOCK = dock
    # GAP-5: (re)install the hover tracker on the active 3D viewer so
    # the Clarify button has a hover point to restore.
    _install_hover_tracker()
    dock.show()
    dock.raise_()
    return dock


def task_strip_dock():
    """The live task strip dock, or None."""
    try:
        import FreeCADGui as Gui
        from PySide import QtWidgets

        mw = Gui.getMainWindow()
        if mw is None:
            return None
        return mw.findChild(
            QtWidgets.QDockWidget, STRIP_DOCK_OBJECT_NAME
        )
    except Exception:
        return None


def hide_task_strip_dock():
    """Hide the task strip dock (re-created on next activation)."""
    dock = task_strip_dock()
    if dock is not None:
        dock.hide()
        return True
    return False
