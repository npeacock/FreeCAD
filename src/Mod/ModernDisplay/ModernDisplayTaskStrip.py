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

R-2 (shown-subset model, Neal 2026-12-11): each view shows a
subset of its tools.  The command row shows only the current
mode's shown list (feature / sketch, persisted per mode); the
More button reveals every other strip tool, right-click pins a
tool into the shown list or removes it, Reset restores the
default subset.  The seven D8 toggles live in one labelled
Settings popup.  The strip fits a laptop because it is a subset,
not because it wraps everything (the pre-R-2 row forced a
2566 px window).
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

# --- R-2 shown-subset model -----------------------------------------------
# Every strip tool, in section order.  The row shows a per-mode
# subset; the rest live behind More.  Pattern/Mirror/Loft/Sweep
# join this list in R-3 (registry) — R-2 works over the current
# tool set.
ALL_STRIP_COMMANDS = tuple(
    command for _section, commands in COMMAND_SECTIONS
    for _label, command in commands if command is not None)
_STRIP_COMMAND_SET = frozenset(ALL_STRIP_COMMANDS)

# Default subsets: the common tools per view.  Feature = the core
# model loop; sketch = the exit-to-solid tools (sketch create /
# modify tools join the strip in later pieces).
DEFAULT_SHOWN = {
    "feature": (
        "Sketcher_NewSketch",
        "Modern_Extrude",
        "Modern_Revolve",
        "Modern_Pocket",
        "Modern_Hole",
        "Modern_Fillet",
        "Modern_Chamfer",
        "Modern_Shell",
    ),
    "sketch": (
        "Sketcher_NewSketch",
        "Modern_Extrude",
        "Modern_Revolve",
        "Modern_Pocket",
        "Modern_OffsetPlane",
    ),
}
_SHOWN_KEYS = {
    "feature": "StripShownFeature",
    "sketch": "StripShownSketch",
}
_SHOWN_PARAM_GROUP = (
    "User parameter:BaseApp/Preferences/Mod/ModernDisplay")
# Persisted form of an empty shown list (empty text means
# "nothing saved yet" and falls back to the defaults).
_SHOWN_EMPTY = "-"


def _check_strip_mode(mode):
    if mode not in DEFAULT_SHOWN:
        raise ValueError("unknown strip mode: %r" % (mode,))
    return mode


def parse_shown_list(text, mode):
    """Persisted comma list -> clean shown list for ``mode``.
    Unknown commands and duplicates drop, order is kept; empty or
    unusable text falls back to the mode's default subset; the
    ``-`` sentinel is a deliberately empty list."""
    _check_strip_mode(mode)
    if (text or "").strip() == _SHOWN_EMPTY:
        return []
    out = []
    for item in (text or "").split(","):
        name = item.strip()
        if name in _STRIP_COMMAND_SET and name not in out:
            out.append(name)
    return out or list(DEFAULT_SHOWN[mode])


def format_shown_list(commands):
    return ",".join(commands) if commands else _SHOWN_EMPTY


def shown_commands(mode):
    """The user's shown list for ``mode``, defaults when nothing
    usable is persisted.  Persists across restarts (user
    parameter, saved on every change)."""
    _check_strip_mode(mode)
    try:
        text = App.ParamGet(_SHOWN_PARAM_GROUP).GetString(
            _SHOWN_KEYS[mode], "")
    except Exception:
        text = ""
    return parse_shown_list(text, mode)


def set_shown_commands(mode, commands):
    """Persist ``commands`` as ``mode``'s shown list (cleaned the
    same way the reader cleans, except that an empty list stays
    empty).  Returns the stored list."""
    _check_strip_mode(mode)
    cleaned = []
    for name in commands:
        if name in _STRIP_COMMAND_SET and name not in cleaned:
            cleaned.append(name)
    App.ParamGet(_SHOWN_PARAM_GROUP).SetString(
        _SHOWN_KEYS[mode], format_shown_list(cleaned))
    App.saveParameter()
    return cleaned


def pin_command(mode, command):
    """Add ``command`` to ``mode``'s shown list.  True when it
    was added, False when already shown or not a strip tool."""
    _check_strip_mode(mode)
    if command not in _STRIP_COMMAND_SET:
        return False
    shown = shown_commands(mode)
    if command in shown:
        return False
    set_shown_commands(mode, shown + [command])
    return True


def unpin_command(mode, command):
    """Remove ``command`` from ``mode``'s shown list.  True when
    something was removed; the tool stays reachable under More."""
    _check_strip_mode(mode)
    shown = shown_commands(mode)
    if command not in shown:
        return False
    shown.remove(command)
    set_shown_commands(mode, shown)
    return True


def reset_shown(mode):
    """Restore ``mode``'s default subset.  Returns the defaults."""
    _check_strip_mode(mode)
    return set_shown_commands(mode, list(DEFAULT_SHOWN[mode]))


def overflow_commands(mode):
    """Strip tools not in ``mode``'s shown list, section order
    (D8 availability is a UI-layer filter on top of this)."""
    shown = shown_commands(mode)
    return [command for command in ALL_STRIP_COMMANDS
            if command not in shown]


def current_strip_mode():
    """ "sketch" while a sketch is in edit, else "feature" — the
    same in-edit read the quick bar uses (sketch edit switches
    the workbench away, so the workbench name cannot say it)."""
    try:
        import FreeCADGui as Gui

        gui_doc = Gui.ActiveDocument
        in_edit = gui_doc.getInEdit() if gui_doc is not None else None
        obj = getattr(in_edit, "Object", None) if in_edit else None
        if obj is not None and obj.isDerivedFrom(
                "Sketcher::SketchObject"):
            return "sketch"
    except Exception:
        pass
    return "feature"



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

class _OverflowRightClickFilter:
    """Event filter on the More menu: a right-click on a tool
    pins it into the shown list instead of running it, and the
    menu stays open.  Subclassed from QObject in __init__ via a
    helper so the class stays importable without Qt at module
    load (same pattern as _HoverTracker)."""

    def __init__(self, on_pin):
        from PySide import QtCore

        class _Filter(QtCore.QObject):
            def eventFilter(self, obj, event):
                if (event.type()
                        == QtCore.QEvent.MouseButtonPress
                        and event.button()
                        == QtCore.Qt.RightButton):
                    action = obj.actionAt(event.pos())
                    command = (action.data()
                               if action is not None else None)
                    if command:
                        on_pin(command)
                        return True
                return False

        self._filter = _Filter()

    def qobject(self):
        return self._filter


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
                "Switch to the %s task.  This strip switches "
                "workbenches — it is not a true tab bar."
                % task_label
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
            "Task strip, not true tabs.", self.widget,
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
        """R-2 shown-subset model: the row shows only the current
        mode's shown list (persisted, per mode); every other strip
        tool lives behind the More button, right-click pins a tool
        from More into the row and right-click on a shown tool
        removes it.  The seven D8 toggles live in one labelled
        Settings popup instead of wearing command labels in the
        row.  The row fits a laptop because it is a subset, not
        because it wraps everything."""
        from PySide import QtCore, QtWidgets

        import ModernDisplayCmd

        self._mode = current_strip_mode()
        self._shown_signature = None
        self._command_buttons = {}
        self._command_labels = {}
        self._command_sections = {}
        for section, commands in COMMAND_SECTIONS:
            for label, command in commands:
                if command is None:
                    continue
                # R-2 short labels: the section label ("Extrude"),
                # not the menu name ("Modern Extrude") — the
                # prefix is internal naming and costs ~50 px a
                # button.  Icon still comes from the command.
                _text = label
                button = QtWidgets.QPushButton(_text, self.widget)
                button.setObjectName("ModernStrip_" + command)
                _cicon = ModernDisplayCmd.modern_command_icon(command)
                if _cicon is not None:
                    button.setIcon(_cicon)
                button.setToolTip(
                    "%s. Right-click to remove it from the shown "
                    "tools." % _text)
                # Default-arg binding: the loop variable must not
                # leak (same pattern as the task buttons).
                button.clicked.connect(
                    lambda _checked=False, cmd=command:
                        _run_strip_command(cmd)
                )
                # R-2: right-click a shown tool to unpin it.
                button.setContextMenuPolicy(
                    QtCore.Qt.CustomContextMenu)
                button.customContextMenuRequested.connect(
                    lambda _pos, cmd=command: self._on_unpin(cmd))
                # F18: the button is also a drag source — drag
                # it onto the S-key quick bar to add the command
                # to the bar's set. A plain click still runs it.
                try:
                    import ModernDisplayQuickBar as _QuickBar

                    _QuickBar.install_strip_drag(button, command)
                except Exception:
                    pass
                button.hide()
                self._command_buttons[command] = button
                self._command_labels[command] = _text
                self._command_sections[command] = section

        # Overflow ("More"): every strip tool not currently shown.
        self._more_button = QtWidgets.QPushButton(
            "More ▾", self.widget)
        self._more_button.setObjectName("ModernStrip_More")
        self._more_button.setToolTip(
            "All other tools for this view. Click one to run it; "
            "right-click one to pin it into the shown tools.")
        self._overflow_menu = QtWidgets.QMenu(self.widget)
        self._overflow_menu.setObjectName("ModernStrip_MoreMenu")
        self._overflow_menu.aboutToShow.connect(
            self._rebuild_overflow_menu)
        self._overflow_filter = _OverflowRightClickFilter(
            self._on_overflow_right_click)
        self._overflow_menu.installEventFilter(
            self._overflow_filter.qobject())
        self._more_button.setMenu(self._overflow_menu)

        # Settings: the seven D8 toggles in one labelled popup.
        self._settings_button = QtWidgets.QPushButton(
            "Settings", self.widget)
        self._settings_button.setObjectName("ModernStrip_Settings")
        self._settings_button.setToolTip(
            "Modern Display settings: what the guided tools do "
            "automatically. Each switch restores the earlier "
            "behaviour when off.")
        self._settings_menu = QtWidgets.QMenu(self.widget)
        self._settings_menu.setObjectName("ModernStrip_SettingsMenu")
        self._build_settings_popup()
        self._settings_button.setMenu(self._settings_menu)

        self._command_row = QtWidgets.QHBoxLayout()
        outer.addLayout(self._command_row)
        self._apply_shown(force=True)

    def _make_toggle(self, label, object_name, tooltip, getter,
                     handler):
        """One checkable D8 toggle button for the Settings popup.
        Checked state is kept in sync by the poll; the handler
        reads the button after the click flips it."""
        from PySide import QtWidgets

        button = QtWidgets.QPushButton(label, self.widget)
        button.setCheckable(True)
        button.setObjectName(object_name)
        button.setToolTip(tooltip)
        try:
            button.setChecked(bool(getter()))
        except Exception:
            button.setChecked(True)
        button.clicked.connect(lambda _checked=False: handler())
        return button

    def _build_settings_popup(self):
        """The seven D8 toggles, labelled as settings (R-2: they
        used to sit unlabelled in the command row, with Versions
        and Macros each appearing twice — the command and the
        toggle that hides it, identical labels)."""
        from PySide import QtWidgets

        import ModernDisplayCmd

        panel = QtWidgets.QWidget(self.widget)
        panel.setObjectName("ModernStrip_SettingsPanel")
        layout = QtWidgets.QVBoxLayout(panel)
        layout.setContentsMargins(8, 6, 8, 6)
        heading = QtWidgets.QLabel("Settings", panel)
        layout.addWidget(heading)
        self._instant3d_button = self._make_toggle(
            "Instant3D", "ModernStrip_Instant3D",
            "Drag-face editing: dragging a committed feature's "
            "face resizes it live (1 mm snap); dragging past zero "
            "flips it between extrude and cut. Off restores "
            "panel-only editing.",
            ModernDisplayCmd.instant3d_enabled,
            self._on_instant3d_clicked)
        self._delete_guard_button = self._make_toggle(
            "Delete guard", "ModernStrip_DeleteGuard",
            "Delete protection: deleting a Body that other "
            "features depend on warns first (Remove / Delete "
            "Anyway / Cancel). Off restores the silent delete.",
            ModernDisplayCmd.delete_guard_enabled,
            self._on_delete_guard_clicked)
        self._tree_double_click_button = self._make_toggle(
            "Double-click edit", "ModernStrip_TreeDoubleClick",
            "Tree double-click: double-clicking a feature in the "
            "tree opens its guided edit panel. Off restores the "
            "plain dialog.",
            ModernDisplayCmd.tree_double_click_guided_edit_enabled,
            self._on_tree_double_click_clicked)
        self._versions_panel_button = self._make_toggle(
            "Show Versions", "ModernStrip_VersionsPanel",
            "Versions panel: local version history of the open "
            "document. Off hides the Versions tool and closes "
            "the panel.",
            ModernDisplayCmd.versions_enabled,
            self._on_versions_panel_clicked)
        self._macros_panel_button = self._make_toggle(
            "Show Macros", "ModernStrip_MacrosPanel",
            "Macros panel: record guided-panel steps as a named "
            "macro and replay them. Off hides the Macros tool "
            "and closes the panel (and stops any recording).",
            ModernDisplayCmd.macros_enabled,
            self._on_macros_panel_clicked)
        self._quick_bar_button = self._make_toggle(
            "S-key quick bar", "ModernStrip_QuickBar",
            "S-key quick bar: press S for a small bar of your "
            "commands at the cursor (drag strip buttons onto it "
            "to customise; a different set shows while "
            "sketching), and D for the confirmation check at "
            "the cursor. Off restores S and D exactly as before.",
            ModernDisplayCmd.quick_bar_enabled,
            self._on_quick_bar_clicked)
        self._form_tools_button = self._make_toggle(
            "Form tools", "ModernStrip_FormTools",
            "Form tools: sculpt a smooth form (primitive cage, "
            "subdivide, push/pull, convert to a solid). Off "
            "hides the Form tool and panel; the Forms workbench "
            "stays in the workbench menu.",
            ModernDisplayCmd.form_tools_enabled,
            self._on_form_tools_clicked)
        for button in (self._instant3d_button,
                       self._delete_guard_button,
                       self._tree_double_click_button,
                       self._versions_panel_button,
                       self._macros_panel_button,
                       self._quick_bar_button,
                       self._form_tools_button):
            layout.addWidget(button)
        action = QtWidgets.QWidgetAction(self._settings_menu)
        action.setDefaultWidget(panel)
        self._settings_menu.addAction(action)
        self._settings_panel = panel

    def _command_available(self, command):
        """False when the tool's own D8 toggle is off (Versions /
        Macros / Form): an off tool is neither shown nor in the
        overflow — Settings is where it comes back."""
        try:
            if command == "Modern_Versions":
                return ModernDisplayCmd.versions_enabled()
            if command == "Modern_Macros":
                return ModernDisplayCmd.macros_enabled()
            if command == "Modern_Form":
                return ModernDisplayCmd.form_tools_enabled()
        except Exception:
            pass
        return True

    def _apply_shown(self, force=False):
        """Lay out the row from the current mode's shown list.
        Hidden tools leave the layout entirely, so they do not
        count toward the strip's minimum width.  Rebuilds only
        when the signature (mode, shown list, D8 availability)
        changes, so the 500 ms poll never moves a button under
        the cursor."""
        shown = shown_commands(self._mode)
        signature = (
            self._mode, tuple(shown),
            tuple(cmd for cmd in ALL_STRIP_COMMANDS
                  if self._command_available(cmd)))
        if not force and signature == self._shown_signature:
            return
        self._shown_signature = signature
        row = self._command_row
        while row.count():
            row.takeAt(0)
        for command in shown:
            button = self._command_buttons.get(command)
            if button is None:
                continue
            if self._command_available(command):
                button.show()
                row.addWidget(button)
            else:
                button.hide()
        for command, button in self._command_buttons.items():
            if command not in shown:
                button.hide()
        row.addWidget(self._more_button)
        row.addWidget(self._settings_button)
        row.addStretch(1)
        self.widget.updateGeometry()

    def _rebuild_overflow_menu(self):
        """The More menu: every available strip tool not shown,
        grouped by section, plus Reset.  Left-click runs the
        tool; right-click pins it (event filter)."""
        from PySide import QtGui

        menu = self._overflow_menu
        menu.clear()
        hint = menu.addAction(
            "Right-click a tool to pin it to the shown tools")
        hint.setEnabled(False)
        shown = shown_commands(self._mode)
        for section, commands in COMMAND_SECTIONS:
            hidden = [command for _label, command in commands
                      if command is not None
                      and command not in shown
                      and self._command_available(command)]
            if not hidden:
                continue
            menu.addSection(section)
            for command in hidden:
                label = self._command_labels.get(command, command)
                action = menu.addAction(label)
                action.setObjectName(
                    "ModernStripOverflow_" + command)
                action.setData(command)
                button = self._command_buttons.get(command)
                if button is not None and not button.icon().isNull():
                    action.setIcon(button.icon())
                action.setToolTip(
                    "%s. Right-click to pin it to the shown "
                    "tools." % label)
                action.triggered.connect(
                    lambda _checked=False, cmd=command:
                        _run_strip_command(cmd))
        menu.addSeparator()
        reset = menu.addAction("Reset shown tools")
        reset.setObjectName("ModernStrip_OverflowReset")
        reset.setToolTip(
            "Restore this view's default shown tools.")
        reset.triggered.connect(
            lambda _checked=False: self._on_reset_shown())

    def _on_overflow_right_click(self, command):
        """Pin an overflow tool into the shown list; the menu
        stays open with the tool moved out of it."""
        if pin_command(self._mode, command):
            App.Console.PrintMessage(
                "ModernDisplay: pinned %s to the %s shown "
                "tools.\n"
                % (self._command_labels.get(command, command),
                   self._mode))
        self._apply_shown()
        self._rebuild_overflow_menu()

    def _on_unpin(self, command):
        """Right-click on a shown tool removes it from the
        shown list (it stays reachable under More)."""
        if unpin_command(self._mode, command):
            App.Console.PrintMessage(
                "ModernDisplay: removed %s from the %s shown "
                "tools (still under More).\n"
                % (self._command_labels.get(command, command),
                   self._mode))
        self._apply_shown()

    def _on_reset_shown(self):
        reset_shown(self._mode)
        self._apply_shown()
        App.Console.PrintMessage(
            "ModernDisplay: %s shown tools reset to defaults.\n"
            % self._mode)

    def shown_tool_commands(self):
        """Commands currently laid out in the row (gate probe)."""
        return [command for command in shown_commands(self._mode)
                if self._command_available(command)]

    def overflow_tool_commands(self):
        """Available commands behind More right now (gate probe)."""
        shown = shown_commands(self._mode)
        return [command for command in ALL_STRIP_COMMANDS
                if command not in shown
                and self._command_available(command)]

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
        # Keep the Settings toggles in sync with their persisted
        # parameters (they can change without a strip click — e.g.
        # a probe toggling one).  Runs on every tick, before the
        # workbench early-return below.
        for attr, getter in (
                ("_instant3d_button",
                 ModernDisplayCmd.instant3d_enabled),
                ("_delete_guard_button",
                 ModernDisplayCmd.delete_guard_enabled),
                ("_tree_double_click_button",
                 ModernDisplayCmd
                 .tree_double_click_guided_edit_enabled),
                ("_versions_panel_button",
                 ModernDisplayCmd.versions_enabled),
                ("_macros_panel_button",
                 ModernDisplayCmd.macros_enabled),
                ("_quick_bar_button",
                 ModernDisplayCmd.quick_bar_enabled),
                ("_form_tools_button",
                 ModernDisplayCmd.form_tools_enabled)):
            try:
                button = getattr(self, attr, None)
                if button is not None:
                    button.setChecked(bool(getter()))
            except Exception:
                pass
        # R-2: the shown list is per mode; entering/leaving sketch
        # edit swaps the row.  _apply_shown is signature-guarded,
        # so this is free when nothing changed.
        try:
            mode = current_strip_mode()
            if mode != self._mode:
                self._mode = mode
            self._apply_shown()
        except Exception:
            pass
        try:
            active = _active_workbench_name()
        except Exception:
            return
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
