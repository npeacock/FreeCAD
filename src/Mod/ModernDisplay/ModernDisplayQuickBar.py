# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay quick command bar (F18) — Gui-layer Python only.

Press S and a small bar of the user's own commands pops up at the
cursor: one set for feature work, another while a sketch is in edit.
The sets are customised by dragging a command button from the task
strip onto the bar (right-click a bar button to remove it, Reset
restores the defaults) and persist as user parameters.

The confirmation corner rides in the same piece: press D while a
guided panel is open or a sketch is in edit and the green check
appears at the cursor; clicking it confirms (the panel's OK, or
Finish Sketch) without travelling back to the panel.

Keys are read by one application event filter, installed once when
the Modern Display workbench first activates.  Stock S/D are sketch
shortcuts claimed at ShortcutOverride stage (no KeyPress is ever
delivered while a sketch is in edit), so the filter accepts the
override for exactly the keys it would handle and Qt then delivers
the KeyPress; with the bar off the override is never claimed.  The filter is inert
unless the bar is enabled (D8: the strip "S-key quick bar" toggle,
persisted ``Mod/ModernDisplay/QuickBar``, default ON): with it off,
S and D do exactly what they did before F18, and Ctrl+K (the
command palette) is untouched either way.  The filter never steals
a key from a text field (line edits, spin boxes, the Python
console, an editable combo), from a modal dialog, or from a
modified keypress (Ctrl/Alt/Meta) — typing is never intercepted.

Layering: Gui Python only.  The bar runs commands through the same
registry the strip uses (``ModernDisplayTaskStrip._run_strip_command``)
and labels/icons come from the S14b helpers in ModernDisplayCmd; no
App object is touched here.  The pure list helpers at the top are
headless-testable (SH-20); everything Qt is built lazily.
"""

import re

import FreeCAD as App

PARAM_GROUP = "User parameter:BaseApp/Preferences/Mod/ModernDisplay"
ENABLED_KEY = "QuickBar"
FEATURE_KEY = "QuickBarFeatureCommands"
SKETCH_KEY = "QuickBarSketchCommands"
MIME_TYPE = "application/x-modern-display-command"
MAX_COMMANDS = 16

DEFAULT_FEATURE_COMMANDS = (
    "Modern_Extrude",
    "Modern_Revolve",
    "Modern_Pocket",
    "Modern_Hole",
    "Modern_Fillet",
    "Modern_Chamfer",
    "Modern_Shell",
    "Modern_CreateSketch",
)

DEFAULT_SKETCH_COMMANDS = (
    "Modern_Line",
    "Modern_Rectangle",
    "Modern_Circle",
    "Modern_Arc",
    "Modern_Dimension",
    "Modern_Trim",
    "Modern_Offset",
    "Modern_SketchMirror",
)

_DEFAULTS = {
    "feature": DEFAULT_FEATURE_COMMANDS,
    "sketch": DEFAULT_SKETCH_COMMANDS,
}
_KEYS = {"feature": FEATURE_KEY, "sketch": SKETCH_KEY}
_COMMAND_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


# ---------------------------------------------------------------------------
# Pure helpers (headless-testable)
# ---------------------------------------------------------------------------

def _param_group():
    return App.ParamGet(PARAM_GROUP)


def parse_command_list(text, defaults):
    """A persisted comma list -> a clean command list.  Empty or
    unusable text falls back to ``defaults``; duplicates and names
    that cannot be command names are dropped, order is kept."""
    out = []
    for item in (text or "").split(","):
        name = item.strip()
        if not name or name in out:
            continue
        if not _COMMAND_NAME.match(name):
            continue
        out.append(name)
        if len(out) >= MAX_COMMANDS:
            break
    return out or list(defaults)


def format_command_list(commands):
    """Command list -> the persisted comma form."""
    return ",".join(commands)


def _check_mode(mode):
    if mode not in _DEFAULTS:
        raise ValueError("unknown quick bar mode: %r" % (mode,))
    return mode


def commands_for_mode(mode):
    """The user's command list for ``mode`` ("feature" / "sketch"),
    defaults when nothing usable is persisted."""
    _check_mode(mode)
    try:
        text = _param_group().GetString(_KEYS[mode], "")
    except Exception:
        text = ""
    return parse_command_list(text, _DEFAULTS[mode])


def set_commands_for_mode(mode, commands):
    """Persist ``commands`` for ``mode`` (cleaned the same way the
    reader cleans).  Returns the stored list."""
    _check_mode(mode)
    cleaned = parse_command_list(
        format_command_list(list(commands)), _DEFAULTS[mode])
    _param_group().SetString(_KEYS[mode], format_command_list(cleaned))
    App.saveParameter()
    return cleaned


def add_command_to_mode(mode, command):
    """Append ``command`` to the mode's set.  Returns True when it
    was added, False when it was already there, unusable, or the
    bar is full — the caller reports, nothing fails silently."""
    _check_mode(mode)
    if not command or not _COMMAND_NAME.match(command):
        return False
    commands = commands_for_mode(mode)
    if command in commands or len(commands) >= MAX_COMMANDS:
        return False
    set_commands_for_mode(mode, commands + [command])
    return True


def remove_command_from_mode(mode, command):
    """Remove ``command`` from the mode's set.  Returns True when
    something was removed.  Removing the last command restores the
    defaults (an empty bar is never persisted)."""
    _check_mode(mode)
    commands = commands_for_mode(mode)
    if command not in commands:
        return False
    commands.remove(command)
    if commands:
        set_commands_for_mode(mode, commands)
    else:
        reset_commands(mode)
    return True


def reset_commands(mode):
    """Restore the mode's default set.  Returns the defaults."""
    _check_mode(mode)
    return set_commands_for_mode(mode, list(_DEFAULTS[mode]))


def quick_bar_enabled():
    """S-key quick bar on/off (persisted user parameter, default
    ON).  The key filter and the strip toggle read this."""
    try:
        return bool(_param_group().GetBool(ENABLED_KEY, True))
    except Exception:
        return True


def set_quick_bar(enabled):
    """Set the quick bar toggle and persist it (D8).  Turning it
    off hides the bar and the confirmation check at once and leaves
    the key filter inert, so S and D behave exactly as before F18;
    turning it on (re)installs the filter."""
    _param_group().SetBool(ENABLED_KEY, bool(enabled))
    App.saveParameter()
    if enabled:
        install_quick_bar()
    else:
        hide_quick_bar()
        hide_confirmation()
    App.Console.PrintMessage(
        "ModernDisplay: S-key quick bar %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def current_mode():
    """ "sketch" while a sketch is in edit, else "feature".
    Sketch edit switches the active workbench away from Modern
    Display (probed 2026-12-11), so the mode is read from the
    document's in-edit object, never from the workbench name."""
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


def confirmation_context():
    """What D would confirm right now: "guided" (a guided panel is
    open), "sketch" (a sketch is in edit), or None — D is only
    intercepted when there is something to confirm, so the key
    keeps its stock meaning everywhere else."""
    try:
        import ModernDisplayGuided as Guided

        if Guided.guided_panel_open():
            return "guided"
    except Exception:
        pass
    if current_mode() == "sketch":
        return "sketch"
    return None


# ---------------------------------------------------------------------------
# The bar + confirmation widgets (Qt; built lazily in the GUI)
# ---------------------------------------------------------------------------

_BAR = None
_BAR_MODE = None
_CONFIRM = None
_CONFIRM_CONTEXT = None
_KEY_FILTER = None
_DRAG_FILTERS = []


def _fallback_label(command):
    name = command
    for prefix in ("Modern_", "Sketcher_", "PartDesign_", "Std_"):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    spaced = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)
    return spaced.replace("_", " ")


def _command_label(command):
    try:
        import ModernDisplayCmd

        label = ModernDisplayCmd.modern_command_label(command)
        if label:
            return label
    except Exception:
        pass
    return _fallback_label(command)


def _command_icon(command):
    try:
        import ModernDisplayCmd

        return ModernDisplayCmd.modern_command_icon(command)
    except Exception:
        return None


def _run_command(command):
    """Run a bar command through the strip's runner (it loads the
    owning workbench first for stock commands)."""
    try:
        import ModernDisplayTaskStrip as TaskStrip

        TaskStrip._run_strip_command(command)
    except Exception as exc:
        App.Console.PrintWarning(
            "ModernDisplay: quick bar could not run %r (%s)\n"
            % (command, exc))


def _clamp_to_screen(widget, pos):
    """Move ``widget`` to ``pos`` (global), kept on the screen the
    cursor is on."""
    try:
        from PySide import QtGui

        screen = QtGui.QGuiApplication.screenAt(pos)
        if screen is None:
            screen = QtGui.QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        x = min(max(pos.x(), area.left()),
                max(area.left(), area.right() - widget.width()))
        y = min(max(pos.y(), area.top()),
                max(area.top(), area.bottom() - widget.height()))
        widget.move(x, y)
    except Exception:
        widget.move(pos)


class _QuickBarWidget(object):
    """Factory holder so the QWidget subclass is defined lazily
    (this module must import headless for SH-20)."""

    _cls = None

    @classmethod
    def make(cls, parent):
        if cls._cls is None:
            from PySide import QtCore, QtWidgets

            class _BarButton(QtWidgets.QPushButton):
                """A bar command button: right-click removes it
                from the set (handled in contextMenuEvent, the
                event a real right-click delivers)."""

                def __init__(self, label, parent, command):
                    super().__init__(label, parent)
                    self._command = command
                    self._bar = parent

                def contextMenuEvent(self, event):
                    self._bar._on_remove(self._command)
                    event.accept()

            class QuickBar(QtWidgets.QWidget):
                def __init__(self, parent):
                    super().__init__(parent)
                    self.setObjectName("ModernQuickBar")
                    self.setWindowFlags(
                        QtCore.Qt.Tool
                        | QtCore.Qt.FramelessWindowHint
                        | QtCore.Qt.WindowStaysOnTopHint)
                    self.setAcceptDrops(True)
                    self._mode = "feature"
                    self._buttons = {}
                    outer = QtWidgets.QVBoxLayout(self)
                    outer.setContentsMargins(6, 4, 6, 4)
                    outer.setSpacing(4)
                    self._row = QtWidgets.QHBoxLayout()
                    self._row.setSpacing(4)
                    outer.addLayout(self._row)
                    hint_row = QtWidgets.QHBoxLayout()
                    self._hint = QtWidgets.QLabel("", self)
                    self._hint.setObjectName("ModernQuickBarHint")
                    hint_row.addWidget(self._hint)
                    hint_row.addStretch(1)
                    reset = QtWidgets.QPushButton("Reset", self)
                    reset.setObjectName("ModernQuickBarReset")
                    reset.setToolTip(
                        "Restore this mode's default command set.")
                    reset.clicked.connect(self._on_reset)
                    hint_row.addWidget(reset)
                    close = QtWidgets.QPushButton("×", self)
                    close.setObjectName("ModernQuickBarClose")
                    close.setToolTip("Close the quick bar (Esc).")
                    close.clicked.connect(lambda: hide_quick_bar())
                    hint_row.addWidget(close)
                    outer.addLayout(hint_row)
                    self.setStyleSheet(
                        "#ModernQuickBar { border: 1px solid palette("
                        "mid); border-radius: 6px; background: "
                        "palette(window); }")

                # -- content -------------------------------------------
                def rebuild(self, mode):
                    self._mode = mode
                    while self._row.count():
                        item = self._row.takeAt(0)
                        widget = item.widget()
                        if widget is not None:
                            widget.deleteLater()
                    self._buttons = {}
                    for command in commands_for_mode(mode):
                        button = _BarButton(
                            _command_label(command), self, command)
                        button.setObjectName(
                            "ModernQuickBar_" + command)
                        button.setProperty("modernCommand", command)
                        icon = _command_icon(command)
                        if icon is not None:
                            button.setIcon(icon)
                        button.setToolTip(
                            "Run %s. Right-click to remove it from "
                            "the bar." % command)
                        button.clicked.connect(
                            lambda _c=False, cmd=command:
                                self._on_run(cmd))
                        self._row.addWidget(button)
                        self._buttons[command] = button
                    self._hint.setText(
                        "%s commands — drag from the strip to add, "
                        "right-click to remove"
                        % ("Sketch" if mode == "sketch"
                           else "Feature"))
                    self.adjustSize()

                def commands_shown(self):
                    return list(self._buttons.keys())

                def button_for(self, command):
                    return self._buttons.get(command)

                # -- actions -------------------------------------------
                def _on_run(self, command):
                    hide_quick_bar()
                    _run_command(command)

                def _on_remove(self, command):
                    if remove_command_from_mode(self._mode, command):
                        App.Console.PrintMessage(
                            "ModernDisplay: quick bar removed %s "
                            "from the %s set.\n"
                            % (command, self._mode))
                    self.rebuild(self._mode)

                def _on_reset(self):
                    reset_commands(self._mode)
                    self.rebuild(self._mode)

                # -- drag-and-drop customise ---------------------------
                def _dropped_command(self, event):
                    mime = event.mimeData()
                    if mime is None or not mime.hasFormat(MIME_TYPE):
                        return None
                    try:
                        return bytes(
                            mime.data(MIME_TYPE)).decode("utf-8")
                    except Exception:
                        return None

                def dragEnterEvent(self, event):
                    if self._dropped_command(event):
                        event.acceptProposedAction()
                    else:
                        event.ignore()

                def dragMoveEvent(self, event):
                    if self._dropped_command(event):
                        event.acceptProposedAction()
                    else:
                        event.ignore()

                def dropEvent(self, event):
                    command = self._dropped_command(event)
                    if not command:
                        event.ignore()
                        return
                    if add_command_to_mode(self._mode, command):
                        App.Console.PrintMessage(
                            "ModernDisplay: quick bar added %s to "
                            "the %s set.\n" % (command, self._mode))
                    else:
                        App.Console.PrintMessage(
                            "ModernDisplay: quick bar: %s is already "
                            "in the %s set (or the bar is full).\n"
                            % (command, self._mode))
                    self.rebuild(self._mode)
                    event.acceptProposedAction()

            cls._cls = QuickBar
        return cls._cls(parent)


def quick_bar_widget():
    """The live quick bar widget, or None."""
    return _BAR


def quick_bar_visible():
    try:
        return _BAR is not None and _BAR.isVisible()
    except Exception:
        return False


def quick_bar_mode():
    """Mode the visible (or last shown) bar was built for."""
    return _BAR_MODE


def show_quick_bar(pos=None, mode=None):
    """Show the bar at ``pos`` (global; default: the cursor) with
    the current mode's command set.  Returns the widget, or None
    when the bar is disabled or there is no GUI."""
    global _BAR, _BAR_MODE
    if not quick_bar_enabled():
        return None
    try:
        import FreeCADGui as Gui
        from PySide import QtGui
    except Exception:
        return None
    mw = Gui.getMainWindow()
    if mw is None:
        return None
    if _BAR is None:
        _BAR = _QuickBarWidget.make(mw)
    _BAR_MODE = mode or current_mode()
    _BAR.rebuild(_BAR_MODE)
    if pos is None:
        pos = QtGui.QCursor.pos()
    _BAR.show()
    _BAR.adjustSize()
    _clamp_to_screen(_BAR, pos)
    _BAR.raise_()
    return _BAR


def hide_quick_bar():
    try:
        if _BAR is not None:
            _BAR.hide()
    except Exception:
        pass


def _confirm_ok():
    """The green check: confirm whatever D was pressed over."""
    context = _CONFIRM_CONTEXT
    if context == "guided":
        # Click the task view's visible OK button — the same path
        # a mouse click on OK takes, so dialog close semantics
        # (accept + teardown) are the stock ones.  A greyed OK
        # (invalid input) keeps the check up and says why.
        try:
            import FreeCADGui as Gui
            from PySide import QtWidgets

            mw = Gui.getMainWindow()
            for box in mw.findChildren(QtWidgets.QDialogButtonBox):
                btn = box.button(QtWidgets.QDialogButtonBox.Ok)
                if btn is not None and btn.isVisible():
                    if not btn.isEnabled():
                        App.Console.PrintMessage(
                            "ModernDisplay: the panel is not ready "
                            "to confirm yet (OK is greyed).\n")
                        return False
                    hide_confirmation()
                    btn.click()
                    return True
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: confirmation failed (%s)\n" % exc)
        return False
    if context == "sketch":
        hide_confirmation()
        try:
            import ModernDisplaySketch as Sketch

            return bool(Sketch.finish_sketch())
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: finish sketch failed (%s)\n" % exc)
            return False
    hide_confirmation()
    return False


def show_confirmation(pos=None):
    """Show the green check at ``pos`` (default: the cursor) when
    there is something to confirm.  Returns the widget or None."""
    global _CONFIRM, _CONFIRM_CONTEXT
    if not quick_bar_enabled():
        return None
    context = confirmation_context()
    if context is None:
        return None
    try:
        import FreeCADGui as Gui
        from PySide import QtCore, QtGui, QtWidgets
    except Exception:
        return None
    mw = Gui.getMainWindow()
    if mw is None:
        return None
    if _CONFIRM is None:
        widget = QtWidgets.QWidget(mw)
        widget.setObjectName("ModernQuickConfirmBar")
        widget.setWindowFlags(
            QtCore.Qt.Tool | QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint)
        row = QtWidgets.QHBoxLayout(widget)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(4)
        ok = QtWidgets.QPushButton("✓", widget)
        ok.setObjectName("ModernQuickConfirmOk")
        ok.setToolTip("Confirm (the panel's OK / Finish Sketch).")
        ok.setStyleSheet(
            "QPushButton { background: #2e7d32; color: white; "
            "font-weight: bold; border-radius: 4px; "
            "padding: 4px 10px; }")
        ok.clicked.connect(lambda _c=False: _confirm_ok())
        row.addWidget(ok)
        dismiss = QtWidgets.QPushButton("×", widget)
        dismiss.setObjectName("ModernQuickConfirmDismiss")
        dismiss.setToolTip("Dismiss (Esc).")
        dismiss.clicked.connect(lambda _c=False: hide_confirmation())
        row.addWidget(dismiss)
        _CONFIRM = widget
    _CONFIRM_CONTEXT = context
    if pos is None:
        pos = QtGui.QCursor.pos()
    _CONFIRM.show()
    _CONFIRM.adjustSize()
    _clamp_to_screen(_CONFIRM, pos)
    _CONFIRM.raise_()
    return _CONFIRM


def hide_confirmation():
    try:
        if _CONFIRM is not None:
            _CONFIRM.hide()
    except Exception:
        pass


def confirmation_widget():
    return _CONFIRM


def confirmation_visible():
    try:
        return _CONFIRM is not None and _CONFIRM.isVisible()
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Drag source on the strip buttons
# ---------------------------------------------------------------------------

def make_drag_mime(command):
    """The mime payload a strip-button drag carries."""
    from PySide import QtCore

    mime = QtCore.QMimeData()
    mime.setData(MIME_TYPE, command.encode("utf-8"))
    mime.setText(command)
    return mime


def install_strip_drag(button, command):
    """Make a strip command button draggable onto the quick bar.
    A plain click still runs the command: the drag only starts
    after the pointer moves past the platform drag distance with
    the button held.  Safe to call repeatedly on the same button."""
    try:
        from PySide import QtCore, QtGui, QtWidgets
    except Exception:
        return False
    if button.property("modernQuickDrag") == command:
        return True
    button.setProperty("modernQuickDrag", command)
    state = {"press_pos": None}

    class _DragFilter(QtCore.QObject):
        def eventFilter(self, obj, event):
            try:
                if event.type() == QtCore.QEvent.MouseButtonPress:
                    if event.button() == QtCore.Qt.LeftButton:
                        state["press_pos"] = event.pos()
                elif event.type() == QtCore.QEvent.MouseMove:
                    press = state["press_pos"]
                    if (press is not None
                            and event.buttons()
                            & QtCore.Qt.LeftButton
                            and (event.pos() - press).manhattanLength()
                            >= QtWidgets.QApplication
                            .startDragDistance()):
                        state["press_pos"] = None
                        drag = QtGui.QDrag(button)
                        drag.setMimeData(make_drag_mime(command))
                        icon = button.icon()
                        if icon is not None and not icon.isNull():
                            drag.setPixmap(icon.pixmap(24, 24))
                        drag.exec(QtCore.Qt.CopyAction)
                        return True
                elif event.type() == QtCore.QEvent.MouseButtonRelease:
                    state["press_pos"] = None
            except Exception:
                pass
            return False

    drag_filter = _DragFilter(button)
    button.installEventFilter(drag_filter)
    _DRAG_FILTERS.append(drag_filter)
    return True


# ---------------------------------------------------------------------------
# The S / D key filter
# ---------------------------------------------------------------------------

def _focus_is_text_entry():
    """True when the focus widget is somewhere S/D are typing:
    line/text edits, spin boxes, an editable combo (the Python
    console is a plain-text edit).  The in-canvas dimension boxes
    are line edits, so they are covered too."""
    try:
        from PySide import QtWidgets

        widget = QtWidgets.QApplication.focusWidget()
        if widget is None:
            return False
        if isinstance(widget, (QtWidgets.QLineEdit,
                               QtWidgets.QTextEdit,
                               QtWidgets.QPlainTextEdit,
                               QtWidgets.QAbstractSpinBox)):
            return True
        if isinstance(widget, QtWidgets.QComboBox) \
                and widget.isEditable():
            return True
    except Exception:
        pass
    return False


def _would_handle(event):
    """True when this S/D keypress is ours to take: bar enabled,
    no Ctrl/Alt/Meta, focus not in a text field, no modal dialog,
    and (for D) something to confirm.  Shared by the
    ShortcutOverride claim and the KeyPress handler so the two
    can never disagree."""
    from PySide import QtCore

    if not quick_bar_enabled():
        return False
    key = event.key()
    if key not in (QtCore.Qt.Key_S, QtCore.Qt.Key_D):
        return False
    if event.modifiers() & (QtCore.Qt.ControlModifier
                            | QtCore.Qt.AltModifier
                            | QtCore.Qt.MetaModifier):
        return False
    if _focus_is_text_entry():
        return False
    try:
        from PySide import QtWidgets

        if QtWidgets.QApplication.activeModalWidget() is not None:
            return False
    except Exception:
        pass
    if key == QtCore.Qt.Key_D and confirmation_context() is None:
        return False
    return True


def _handle_key(event):
    """S toggles the bar, D raises the confirmation check, Esc
    dismisses either.  Returns True when the key was consumed."""
    from PySide import QtCore

    if not quick_bar_enabled():
        return False
    key = event.key()
    if key == QtCore.Qt.Key_Escape:
        if quick_bar_visible() or confirmation_visible():
            hide_quick_bar()
            hide_confirmation()
            return True
        return False
    if key not in (QtCore.Qt.Key_S, QtCore.Qt.Key_D):
        return False
    modifiers = event.modifiers()
    if modifiers & (QtCore.Qt.ControlModifier
                    | QtCore.Qt.AltModifier
                    | QtCore.Qt.MetaModifier):
        return False
    if _focus_is_text_entry():
        return False
    try:
        from PySide import QtWidgets

        if QtWidgets.QApplication.activeModalWidget() is not None:
            return False
    except Exception:
        pass
    if event.isAutoRepeat():
        # A held key toggles once (the first press); repeats are
        # swallowed so the bar does not flicker — but only after
        # the typing guards above, so holding S in a text field
        # still types.
        return True
    if key == QtCore.Qt.Key_S:
        if quick_bar_visible():
            hide_quick_bar()
        else:
            show_quick_bar()
        return True
    # D: only when there is something to confirm.
    if confirmation_context() is None:
        return False
    show_confirmation()
    return True


def install_quick_bar():
    """Install the S/D key filter once per session (GUI only).
    The filter stays installed; the persisted toggle gates whether
    it acts, so turning the bar off restores S and D exactly."""
    global _KEY_FILTER
    if _KEY_FILTER is not None:
        return False
    try:
        from PySide import QtCore, QtWidgets
    except Exception:
        return False
    app = QtWidgets.QApplication.instance()
    if app is None:
        return False

    class _KeyFilter(QtCore.QObject):
        def eventFilter(self, obj, event):
            try:
                if event.type() == QtCore.QEvent.ShortcutOverride:
                    if _would_handle(event):
                        # Claim the key from any stock shortcut
                        # (S/D are stock sketch shortcuts); Qt
                        # then delivers the KeyPress normally.
                        event.accept()
                        return True
                    return False
                if event.type() == QtCore.QEvent.KeyPress:
                    return _handle_key(event)
            except Exception:
                pass
            return False

    _KEY_FILTER = _KeyFilter()
    app.installEventFilter(_KEY_FILTER)
    return True


def quick_bar_installed():
    return _KEY_FILTER is not None
