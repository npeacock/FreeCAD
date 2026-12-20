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
default subset.  The D8 toggles live in one labelled
Settings popup.  The strip fits a laptop because it is a subset,
not because it wraps everything (the pre-R-2 row forced a
2566 px window).
"""

import time

import FreeCAD as App
import ModernDisplayCmd
import ModernDisplayRegistry as _Registry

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
    # ASM-1: hidden while the Assembly tools toggle is off, so
    # the strip is exactly the pre-ASM-1 strip then.
    ("Assembly", "AssemblyWorkbench"),
)

# R-3: strip sections derive from the leaf registry (section,
# label, and order stated once per tool there).  Pattern / Mirror /
# Loft / Sweep are in the Solid section now -- behind More until
# pinned (Neal's shown-subset model), not hidden.  The Sketch
# section's New sketch runs the guided create flow, the same flow
# the menu and quick bar run (H-S5).
COMMAND_SECTIONS = _Registry.strip_sections()


def strip_commands():
    """The Piece 8 command sections (see COMMAND_SECTIONS)."""
    return COMMAND_SECTIONS

# --- R-2 shown-subset model -----------------------------------------------
# Every strip tool, in section order.  The row shows a per-mode
# subset; the rest live behind More.
ALL_STRIP_COMMANDS = tuple(
    command for _section, commands in COMMAND_SECTIONS
    for _label, command in commands if command is not None)
_STRIP_COMMAND_SET = frozenset(ALL_STRIP_COMMANDS)

# Default subsets: the common tools per view.  Feature = the core
# model loop; sketch = the exit-to-solid tools (sketch create /
# modify tools join the strip in later pieces).
# R-3: default subsets derive from the registry.
DEFAULT_SHOWN = dict(
    (mode, _Registry.strip_default_shown(mode))
    for mode in _Registry.MODES)
_SHOWN_KEYS = {
    "feature": "StripShownFeature",
    "sketch": "StripShownSketch",
}
_SHOWN_PARAM_GROUP = _Registry.PARAM_GROUP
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
        # R-3: a pre-R-3 persisted list names the stock sketch
        # command; it maps to the guided flow (H-S5).
        name = _Registry.SHOWN_ALIASES.get(item.strip(), item.strip())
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
    """Run a strip command button's command (Piece 8).  Every
    strip tool is registered by this workbench (R-3 registry), so
    no stock-workbench loading is needed first.  A guided command
    that refuses because a panel is already open just warns — the
    strip never stacks a second panel."""
    try:
        import FreeCADGui as Gui

        try:
            # UI-7: the marking menu Repeat slot repeats the
            # last tool run from the strip / S quick bar.
            import ModernDisplayChrome as _Chrome

            _Chrome.note_command_run(command)
        except Exception:
            pass
        Gui.runCommand(command)
    except Exception as exc:
        import ModernDisplayPanelBase as _PanelBase
        _PanelBase.visible_refusal(
            "That tool could not be opened (%s)." % exc)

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
        import ModernDisplayPanelBase as _PanelBase
        _PanelBase.visible_refusal(
            "The pick list could not be shown (%s)." % exc)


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
                "Switch to the %s tools." % task_label)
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
        self._build_first_run_banner(outer)
        self._build_command_row(outer)
        self._timer = QtCore.QTimer(self.widget)
        self._timer.setInterval(500)
        self._timer.timeout.connect(self._refresh_checked)
        self._timer.start()
        self._last_active = None
        self._refresh_task_visibility()
        self._refresh_checked()

    def _build_first_run_banner(self, outer):
        """R-13 first-run teaching: a one-time welcome banner
        teaching S / D / Ctrl+K and where Settings lives.
        Shown only while
        ModernDisplayFirstRun.should_show_banner() (teaching
        on, not yet dismissed); the poll keeps visibility in
        sync, so dismissing it -- or turning the teaching
        switch off in Settings -- hides it at once and it
        never returns.

        The banner floats over the top of the canvas instead
        of sitting in the strip layout: in-layout it resized
        the strip (and with it the canvas) for exactly the
        first session, shifting every canvas pick under the
        user -- measured breaking the s5/s7/s9 sketch gates
        deterministically.  Floating, it changes no layout
        and never steals focus.  The frame must NOT be
        mouse-transparent: that attribute on a parent makes
        the whole subtree transparent in Qt, so clearing it
        on the buttons alone left "Got it" unclickable in
        the owner's hands-on test while programmatic gate
        clicks still passed.  The background is stated
        explicitly, because the stock stylesheet left the
        styled panel transparent over the ribbon."""
        from PySide import QtCore, QtWidgets

        import ModernDisplayFirstRun as FirstRun

        try:
            import FreeCADGui as Gui

            parent = Gui.getMainWindow() or self.widget
        except Exception:
            parent = self.widget
        banner = QtWidgets.QFrame(parent)
        banner.setObjectName("ModernFirstRunBanner")
        banner.setFrameShape(QtWidgets.QFrame.StyledPanel)
        banner.setAutoFillBackground(True)
        # Opaque in every theme: the welcome text must read
        # over whatever canvas or tool row sits behind it.
        banner.setStyleSheet(
            "QFrame#ModernFirstRunBanner {"
            " background: #fff7dd;"
            " border: 1px solid #8a7a3a;"
            " border-radius: 6px; }"
            "QFrame#ModernFirstRunBanner QLabel {"
            " background: transparent; color: #222222; }")
        banner.setAttribute(
            QtCore.Qt.WA_ShowWithoutActivating, True)
        banner.setFocusPolicy(QtCore.Qt.NoFocus)
        row = QtWidgets.QHBoxLayout(banner)
        row.setContentsMargins(6, 4, 6, 4)
        label = QtWidgets.QLabel(FirstRun.banner_text(), banner)
        label.setObjectName("ModernFirstRunBannerText")
        label.setWordWrap(True)
        row.addWidget(label, 1)
        key_map = QtWidgets.QPushButton("Show key map", banner)
        key_map.setObjectName("ModernFirstRunKeyMap")
        key_map.setToolTip(
            "The full key map and a summary of what turning on "
            "Modern Display set up.")
        key_map.clicked.connect(self._on_banner_key_map)
        row.addWidget(key_map)
        dismiss = QtWidgets.QPushButton("Got it", banner)
        dismiss.setObjectName("ModernFirstRunDismiss")
        dismiss.setToolTip(
            "Dismiss the welcome banner. It will not show "
            "again; the key map stays in Settings and the menu.")
        dismiss.clicked.connect(self._on_banner_dismiss)
        row.addWidget(dismiss)
        self._first_run_banner = banner
        # Esc dismisses too, but only as the last word: a
        # window shortcut stole Esc from the quick bar
        # (measured, F18 gate), so this is an event filter
        # on the main window instead.  Key events reach it
        # only after the focus widget and the application
        # filters have had them, and it still stands aside
        # for the quick bar, an open panel, a modal dialog
        # and text fields, so Esc keeps its usual jobs and
        # dismisses the banner only when nothing else
        # wants it.
        self._banner_esc = None
        strip = self

        class _BannerEscFilter(QtCore.QObject):
            def eventFilter(self, _obj, event):
                if event.type() != QtCore.QEvent.KeyPress \
                        or event.key() != QtCore.Qt.Key_Escape:
                    return False
                banner = getattr(
                    strip, "_first_run_banner", None)
                if banner is None or not banner.isVisible():
                    return False
                try:
                    app = QtWidgets.QApplication.instance()
                    if app is not None and (
                            app.activeModalWidget() is not None
                            or app.activePopupWidget()
                            is not None):
                        return False
                    focus = app.focusWidget() if app else None
                    if isinstance(focus, (
                            QtWidgets.QLineEdit,
                            QtWidgets.QTextEdit,
                            QtWidgets.QPlainTextEdit,
                            QtWidgets.QComboBox)):
                        return False
                    import ModernDisplayQuickBar as _QuickBar

                    if _QuickBar.quick_bar_visible():
                        return False
                    import ModernDisplayPanelBase as _PanelBase

                    if _PanelBase.get_active_panel() is not None:
                        return False
                except Exception:
                    pass
                strip._on_banner_dismiss()
                return True

        try:
            self._banner_esc = _BannerEscFilter(parent)
            parent.installEventFilter(self._banner_esc)
        except Exception:
            self._banner_esc = None
        banner.setVisible(FirstRun.should_show_banner())
        self._position_first_run_banner()

    def _sync_banner_escape(self):
        # The Esc filter checks banner visibility itself on
        # every key press; nothing to sync.
        return None

    def _position_first_run_banner(self):
        """Float the banner centred over the canvas top edge,
        clear of the tool row.  Called on build and on every
        poll tick while visible, so window resizes and dock
        moves keep it placed; it is in no layout, so placing
        it moves nothing else.

        The anchor is the bottom of whichever top dock is
        actually showing (the modern ribbon in chrome mode,
        the task strip otherwise) and the top of the central
        canvas, whichever is lower.  Anchoring to the strip
        widget alone put the banner over the ribbon in
        chrome mode, because the hidden strip keeps its old
        height while the ribbon is taller."""
        banner = getattr(self, "_first_run_banner", None)
        if banner is None or not banner.isVisible():
            return
        try:
            from PySide import QtCore, QtGui, QtWidgets

            parent = banner.parentWidget()
            if parent is None:
                return
            # Centre over the canvas, not the whole window:
            # centred on the window at 1366 the banner ran
            # over the browser tree on the left.
            canvas_rect = None
            central = getattr(parent, "centralWidget", None)
            if callable(central):
                canvas = central()
                if canvas is not None and canvas.isVisible() \
                        and canvas.width() > 200:
                    top_left = canvas.mapTo(
                        parent, QtCore.QPoint(0, 0))
                    canvas_rect = QtCore.QRect(
                        top_left, canvas.size())
            avail = (canvas_rect.width()
                     if canvas_rect is not None
                     else parent.width())
            # Reserve the canvas top-right corner for the
            # view cube: at 1366 a full-width centred banner
            # covered it.
            reserve = 150 if avail > 700 else 0
            width = min(920, max(320, avail - reserve - 16))
            banner.setFixedWidth(width)
            # Height from the wrapped text itself: adjustSize
            # over-estimated it (110 px for three lines),
            # leaving a tall empty box under the words.
            label = banner.findChild(
                QtWidgets.QLabel, "ModernFirstRunBannerText")
            if label is not None:
                buttons = 0
                for name in ("ModernFirstRunKeyMap",
                             "ModernFirstRunDismiss"):
                    button = banner.findChild(
                        QtWidgets.QPushButton, name)
                    if button is not None:
                        buttons += button.sizeHint().width() + 6
                text_width = max(160, width - buttons - 18)
                metrics = QtGui.QFontMetrics(label.font())
                text_height = metrics.boundingRect(
                    0, 0, text_width, 10000,
                    QtCore.Qt.TextWordWrap,
                    label.text()).height()
                banner.setFixedHeight(
                    max(44, text_height + 12))
            else:
                banner.adjustSize()
            top = 0
            for name in ("ModernChromeRibbonDock",
                         STRIP_DOCK_OBJECT_NAME):
                dock = parent.findChild(
                    QtWidgets.QDockWidget, name)
                if dock is not None and dock.isVisible():
                    bottom = dock.mapTo(
                        parent,
                        QtCore.QPoint(0, dock.height())).y()
                    top = max(top, bottom)
            central = getattr(parent, "centralWidget", None)
            if callable(central):
                canvas = central()
                if canvas is not None and canvas.isVisible():
                    top = max(top, canvas.mapTo(
                        parent, QtCore.QPoint(0, 0)).y())
            if top <= 0:
                origin = self.widget.mapTo(
                    parent,
                    QtCore.QPoint(0, self.widget.height()))
                top = origin.y()
            if canvas_rect is not None:
                x = canvas_rect.left() + max(
                    8, (canvas_rect.width() - reserve
                        - width) // 2)
            else:
                x = max(8, (parent.width() - width) // 2)
            x = max(8, min(x, parent.width() - width - 8))
            y = max(8, min(top + 6,
                           parent.height()
                           - banner.height() - 8))
            banner.move(x, y)
            banner.raise_()
        except Exception:
            pass

    def _on_banner_dismiss(self):
        import ModernDisplayFirstRun as FirstRun

        FirstRun.mark_first_run_shown()
        self._first_run_banner.hide()
        self._sync_banner_escape()

    def _on_banner_key_map(self):
        import ModernDisplayFirstRun as FirstRun

        # Reading the key map is the teaching delivered; the
        # banner has done its one-time job.
        FirstRun.mark_first_run_shown()
        self._first_run_banner.hide()
        self._sync_banner_escape()
        FirstRun.open_key_map()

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

        # Settings: the D8 toggles in one labelled popup.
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
        """The one Settings home (R-13): every D8 toggle,
        grouped, registry-rendered.  R-2 moved the toggles off
        the command row into this labelled popup; R-3 made the
        list derive from the registry; R-13 completed it --
        selection switching and sketch health join from the
        menu / sketch palette, and the selection readout, the
        D check and the first-run welcome get switches here.
        Nothing is restated: groups, labels, object names,
        tooltips, getters and setters all come from the
        registry leaf.  The list scrolls so the popup fits a
        laptop screen however many switches there are, and
        the key map is one click from here."""
        from PySide import QtCore, QtWidgets

        panel = QtWidgets.QWidget(self.widget)
        panel.setObjectName("ModernStrip_SettingsPanel")
        panel.setMinimumWidth(360)
        layout = QtWidgets.QVBoxLayout(panel)
        layout.setContentsMargins(8, 6, 8, 6)
        heading = QtWidgets.QLabel("Settings", panel)
        layout.addWidget(heading)
        summary = QtWidgets.QLabel(
            "Every Modern Display switch lives here. Turning "
            "one off restores the earlier behaviour.", panel)
        summary.setObjectName("ModernStrip_SettingsSummary")
        summary.setWordWrap(True)
        layout.addWidget(summary)

        scroll = QtWidgets.QScrollArea(panel)
        scroll.setObjectName("ModernStrip_SettingsScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(
            QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setMaximumHeight(480)
        content = QtWidgets.QWidget(scroll)
        content_layout = QtWidgets.QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 4, 0)
        self._toggle_buttons = {}
        for group, toggles in _Registry.settings_groups():
            group_label = QtWidgets.QLabel(group, content)
            group_label.setObjectName(
                "ModernStrip_SettingsGroup_" + group.replace(
                    " ", "_"))
            content_layout.addWidget(group_label)
            for toggle in toggles:
                button = self._make_toggle(
                    toggle["label"], toggle["object_name"],
                    toggle["tooltip"],
                    self._toggle_fn(toggle, "getter"),
                    lambda tid=toggle["id"]:
                        self._on_toggle_clicked(tid))
                self._toggle_buttons[toggle["id"]] = button
                content_layout.addWidget(button)
        content_layout.addStretch(1)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        self._settings_scroll = scroll

        key_map = QtWidgets.QPushButton(
            "Show key map and setup summary", panel)
        key_map.setObjectName("ModernStrip_KeyMap")
        key_map.setToolTip(
            "What S, D and Ctrl+K do, and what turning on "
            "Modern Display set up.")
        key_map.clicked.connect(self._on_settings_key_map)
        layout.addWidget(key_map)
        self._settings_key_map_button = key_map

        action = QtWidgets.QWidgetAction(self._settings_menu)
        action.setDefaultWidget(panel)
        self._settings_menu.addAction(action)
        self._settings_panel = panel

    def _on_settings_key_map(self):
        self._settings_menu.hide()
        try:
            import ModernDisplayFirstRun as FirstRun

            FirstRun.open_key_map()
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "The key map could not be opened (%s)." % exc)

    @staticmethod
    def _toggle_fn(toggle, which):
        """Resolve a registry toggle's getter/setter by name."""
        import importlib

        module, fn = toggle[which]
        return getattr(importlib.import_module(module), fn)

    def _on_toggle_clicked(self, toggle_id):
        toggle = _Registry.toggle(toggle_id)
        try:
            self._toggle_fn(toggle, "setter")(
                self._toggle_buttons[toggle_id].isChecked())
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "The %s setting could not be changed (%s)."
                % (toggle["label"], exc))
        self._refresh_checked()

    def _command_available(self, command):
        """False when the tool's own D8 toggle is off (Versions /
        Macros / Form): an off tool is neither shown nor in the
        overflow — Settings is where it comes back.  R-3: which
        toggle gates which tool derives from the registry."""
        # ASM-2: a tool may sit behind two toggles (guided
        # joint); every one must be on for it to show.
        for toggle in _Registry.toggles_for_command(command):
            try:
                if not self._toggle_fn(toggle, "getter")():
                    return False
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

    def _refresh_task_visibility(self):
        """ASM-1 D8: the Assembly task button exists only while
        the Assembly tools toggle is on."""
        button = self._buttons.get("Assembly")
        if button is None:
            return
        try:
            visible = ModernDisplayCmd.assembly_tools_enabled()
        except Exception:
            visible = True
        button.setVisible(bool(visible))

    def _on_task_clicked(self, label):
        try:
            activate_task(label)
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "Could not switch to the %s tools (%s)."
                % (label, exc))
        self._refresh_checked()

    def _refresh_checked(self):
        # Keep the Settings toggles in sync with their persisted
        # parameters (they can change without a strip click — e.g.
        # a probe toggling one).  Runs on every tick, before the
        # workbench early-return below.
        for toggle in _Registry.strip_toggles():
            try:
                button = self._toggle_buttons.get(toggle["id"])
                if button is not None:
                    button.setChecked(
                        bool(self._toggle_fn(toggle, "getter")()))
            except Exception:
                pass
        self._refresh_task_visibility()
        # R-13: the welcome banner follows the teaching state
        # (dismissed, or its Settings switch flipped either way).
        try:
            import ModernDisplayFirstRun as _FirstRun

            banner = getattr(self, "_first_run_banner", None)
            if banner is not None:
                banner.setVisible(_FirstRun.should_show_banner())
                self._sync_banner_escape()
                self._position_first_run_banner()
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

def open_settings_home():
    """Open the one Settings home (R-13): the strip Settings
    popup with every switch, shown at the Settings button.
    The menu/palette Settings command routes here, so the
    switches are findable even with the strip hidden (the
    strip dock is shown first).  Returns the popup menu, or
    None with no GUI."""
    try:
        import FreeCADGui as Gui
        from PySide import QtCore, QtWidgets
    except Exception:
        return None
    if ensure_task_strip_dock() is None:
        return None
    mw = Gui.getMainWindow()
    if mw is None:
        return None
    if _TASK_STRIP is not None:
        _TASK_STRIP._refresh_checked()
    button = mw.findChild(QtWidgets.QPushButton,
                          "ModernStrip_Settings")
    menu = mw.findChild(QtWidgets.QMenu,
                        "ModernStrip_SettingsMenu")
    if button is None or menu is None:
        return None
    menu.popup(button.mapToGlobal(
        QtCore.QPoint(0, button.height())))
    return menu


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
