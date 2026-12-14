# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay quick command bar (F18 + R-4) — Gui-layer Python only.

Press S and a small bar of the user's own commands pops up at the
cursor: one shown subset for feature work, another while a sketch
is in edit, and the assembly set while an assembly is in edit
(ASM-9; with Assembly tools off the feature set shows instead, so
the D8 toggle restores the earlier bar exactly).  Add… opens a picker over every registered command
(registry-derived groups, both modes); click or right-click a
picker row to pin/unpin it, right-click a shown button to remove
it, and Reset restores the defaults.  Remove and Reset offer Undo
in the bar.  Dragging a strip button onto the bar still works.
Each mode's subset persists as a user parameter.

The confirmation corner rides in the same piece: press D while a
guided panel is open or a sketch is in edit and the green check
appears at the cursor; clicking it confirms (the panel's OK, or
Finish Sketch) without travelling back to the panel.

Keys are read by one application event filter, installed once when
the Modern Display workbench first activates.  Stock S/D are sketch
shortcuts claimed at ShortcutOverride stage (no KeyPress is ever
delivered while a sketch is in edit), so the filter accepts the
override for exactly the keys it would handle and Qt then delivers
the KeyPress; with a key's switch off its override is never claimed.
R-13 split the one F18 switch in two (D8): "S-key quick bar"
(persisted ``Mod/ModernDisplay/QuickBar``) governs S only and
"D-key confirm check" (``Mod/ModernDisplay/ConfirmKey``) governs
D only, both default ON.  A profile from before the split has no
ConfirmKey value: D then follows the old joint switch until
either switch is touched, and touching one first writes the
other key's current state explicitly -- so splitting never
silently turns a key back on.  With a switch off its key does
exactly what it did before F18, and Ctrl+K (the command palette)
is untouched either way.  The filter never steals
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

import ModernDisplayRegistry as _Registry

PARAM_GROUP = _Registry.PARAM_GROUP
ENABLED_KEY = _Registry.toggle("quick_bar")["param"]
CONFIRM_KEY = _Registry.toggle("confirm_key")["param"]
FEATURE_KEY = "QuickBarFeatureCommands"
SKETCH_KEY = "QuickBarSketchCommands"
ASSEMBLY_KEY = "QuickBarAssemblyCommands"
MIME_TYPE = "application/x-modern-display-command"
MAX_COMMANDS = 16
# Persisted form of a deliberately empty shown subset (empty text
# means "nothing saved yet" and falls back to the defaults, the
# same convention as the task strip's shown lists).
EMPTY_COMMANDS = "-"
_REGISTERED_COMMANDS = frozenset(_Registry.command_names())

# R-3: default sets derive from the registry (membership + order
# stated once per command there).
DEFAULT_FEATURE_COMMANDS = _Registry.quickbar_defaults("feature")
DEFAULT_SKETCH_COMMANDS = _Registry.quickbar_defaults("sketch")
DEFAULT_ASSEMBLY_COMMANDS = _Registry.quickbar_defaults("assembly")

_DEFAULTS = {
    "feature": DEFAULT_FEATURE_COMMANDS,
    "sketch": DEFAULT_SKETCH_COMMANDS,
    "assembly": DEFAULT_ASSEMBLY_COMMANDS,
}
_KEYS = {"feature": FEATURE_KEY, "sketch": SKETCH_KEY,
         "assembly": ASSEMBLY_KEY}
_COMMAND_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
# One pending Undo per mode (session state; see remember_undo).
_UNDO = {}


# ---------------------------------------------------------------------------
# Pure helpers (headless-testable)
# ---------------------------------------------------------------------------

def _param_group():
    return App.ParamGet(PARAM_GROUP)


def parse_command_list(text, defaults):
    """A persisted comma list -> a clean command list.  Empty or
    unusable text falls back to ``defaults``; the ``-`` sentinel
    is a deliberately empty subset; duplicates and names that
    cannot be command names are dropped, order is kept."""
    if (text or "").strip() == EMPTY_COMMANDS:
        return []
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
    """Command list -> the persisted comma form (``-`` if empty)."""
    return ",".join(commands) if commands else EMPTY_COMMANDS


def _check_mode(mode):
    if mode not in _DEFAULTS:
        raise ValueError("unknown quick bar mode: %r" % (mode,))
    return mode


def _registered_only(commands):
    """Registered commands only, de-duplicated, capped.  The
    registry is the picker's data source, so a stale or hand-
    edited persisted name cannot resurrect a hidden tool."""
    out = []
    for command in commands:
        if command in _REGISTERED_COMMANDS and command not in out:
            out.append(command)
            if len(out) >= MAX_COMMANDS:
                break
    return out


def commands_for_mode(mode):
    """The user's shown subset for ``mode`` ("feature" / "sketch" /
    "assembly"),
    defaults when nothing usable is persisted.  A deliberately
    empty subset stays empty (Add… / Reset remain on the bar)."""
    _check_mode(mode)
    try:
        text = _param_group().GetString(_KEYS[mode], "")
    except Exception:
        text = ""
    if (text or "").strip() == EMPTY_COMMANDS:
        return []
    cleaned = _registered_only(
        parse_command_list(text, _DEFAULTS[mode]))
    return cleaned or list(_DEFAULTS[mode])


def set_commands_for_mode(mode, commands):
    """Persist ``commands`` for ``mode`` (registered commands only;
    an empty list stays empty).  Returns the stored list.  A direct
    set invalidates any pending Undo for the mode; the bar's own
    change paths record Undo after calling this."""
    _check_mode(mode)
    cleaned = _registered_only(list(commands))
    _param_group().SetString(_KEYS[mode], format_command_list(cleaned))
    App.saveParameter()
    _UNDO.pop(mode, None)
    return cleaned


def add_command_to_mode(mode, command):
    """Pin ``command`` into the mode's subset.  Returns True when
    it was added, False when it was already there, unregistered,
    or the bar is full — the caller reports, nothing fails
    silently."""
    _check_mode(mode)
    if command not in _REGISTERED_COMMANDS:
        return False
    commands = commands_for_mode(mode)
    if command in commands or len(commands) >= MAX_COMMANDS:
        return False
    set_commands_for_mode(mode, commands + [command])
    return True


def remove_command_from_mode(mode, command):
    """Unpin ``command`` from the mode's subset.  Returns True
    when something was removed.  Removing the last command leaves
    an empty subset (the strip's shown-list convention), never a
    surprise reset to defaults."""
    _check_mode(mode)
    commands = commands_for_mode(mode)
    if command not in commands:
        return False
    commands.remove(command)
    set_commands_for_mode(mode, commands)
    return True


def reset_commands(mode):
    """Restore the mode's default subset.  Returns the defaults."""
    _check_mode(mode)
    return set_commands_for_mode(mode, list(_DEFAULTS[mode]))


def command_available(command):
    """False when ``command`` is hidden by its own D8 toggle
    (Versions / Macros / Form / Clean up sketch): it is then
    neither shown on the bar nor pin-able from the picker until
    the toggle is turned back on.  State toggles that do not
    control a command's visibility never hide it."""
    # ASM-2: every controlling toggle must be on (the guided
    # joint entry sits behind two).
    for toggle in _Registry.toggles_for_command(command):
        if not _Registry.toggle_controls_command(toggle, command):
            continue
        try:
            if not _param_group().GetBool(
                    toggle["param"], toggle.get("default", True)):
                return False
        except Exception:
            pass
    return True


def off_toggle_label(command):
    """Label of the first controlling D8 toggle that is off for
    ``command`` (ASM-2: there may be two), or a generic phrase."""
    for toggle in _Registry.toggles_for_command(command):
        if not _Registry.toggle_controls_command(toggle, command):
            continue
        try:
            if not _param_group().GetBool(
                    toggle["param"], toggle.get("default", True)):
                return toggle["label"]
        except Exception:
            pass
    return "its Settings toggle"


def visible_commands_for_mode(mode):
    """Shown subset with D8-hidden tools filtered out (the pinned
    list itself is preserved while a toggle is off)."""
    return [command for command in commands_for_mode(mode)
            if command_available(command)]


# Undo is recorded by the bar's change paths (picker pin/unpin,
# right-click remove, drag add, Reset).  It is session state, not
# persisted: the subset itself is what survives a restart.
def remember_undo(mode, previous, message):
    """Record ``previous`` as the subset Undo restores for
    ``mode``, with the plain-words ``message`` the bar shows."""
    _check_mode(mode)
    previous = _registered_only(list(previous))
    if previous == commands_for_mode(mode):
        _UNDO.pop(mode, None)
        return False
    _UNDO[mode] = (previous, message)
    return True


def undo_state(mode):
    """(previous subset, message) pending for ``mode``, or None."""
    _check_mode(mode)
    state = _UNDO.get(mode)
    if state is None or state[0] == commands_for_mode(mode):
        return None
    return state


def undo_last_change(mode):
    """Restore the subset recorded by remember_undo.  Returns the
    restored list, or None when nothing is pending."""
    state = undo_state(mode)
    if state is None:
        return None
    return set_commands_for_mode(mode, list(state[0]))


def clear_undo(mode=None):
    """Drop pending Undo (one mode, or both when ``mode`` is None)."""
    if mode is None:
        _UNDO.clear()
    else:
        _check_mode(mode)
        _UNDO.pop(mode, None)


def quick_bar_enabled():
    """S-key quick bar on/off (persisted user parameter, default
    ON).  The key filter and the strip toggle read this."""
    try:
        return bool(_param_group().GetBool(ENABLED_KEY, True))
    except Exception:
        return True


def _param_present(key):
    """True when ``key`` has an explicitly persisted value."""
    try:
        group = _param_group()
        for listing in (group.GetBools(),):
            for item in listing:
                name = item[0] if isinstance(item, (list, tuple)) \
                    else item
                if name == key:
                    return True
    except Exception:
        pass
    return False


def confirm_key_enabled():
    """D-key confirm check on/off (persisted, default ON).
    R-13 split: with no explicit ConfirmKey value yet (a profile
    from before the split) D follows the old joint QuickBar
    switch, so a user who turned S/D off together stays off."""
    try:
        if not _param_present(CONFIRM_KEY):
            return quick_bar_enabled()
        return bool(_param_group().GetBool(CONFIRM_KEY, True))
    except Exception:
        return True


def set_confirm_key(enabled):
    """Set the D-key confirm check toggle and persist it (D8).
    Turning it off hides the check at once and leaves D exactly
    as before F18; S is governed by its own switch."""
    _param_group().SetBool(CONFIRM_KEY, bool(enabled))
    App.saveParameter()
    if enabled:
        install_quick_bar()
    else:
        hide_confirmation()
    App.Console.PrintMessage(
        "ModernDisplay: D-key confirm check %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def set_quick_bar(enabled):
    """Set the S-key quick bar toggle and persist it (D8).
    Turning it off hides the bar at once and leaves S exactly
    as before F18; turning it on (re)installs the filter.  The
    D check has its own switch since R-13: the first touch of
    this switch in a pre-split profile writes D's current
    (joint-switch) state explicitly first, so splitting the
    switches never silently turns D back on."""
    if not _param_present(CONFIRM_KEY):
        _param_group().SetBool(CONFIRM_KEY, confirm_key_enabled())
    _param_group().SetBool(ENABLED_KEY, bool(enabled))
    App.saveParameter()
    if enabled:
        install_quick_bar()
    else:
        hide_quick_bar()
    App.Console.PrintMessage(
        "ModernDisplay: S-key quick bar %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def _assembly_in_edit():
    """True while an assembly is the active in-edit object and
    Assembly tools are on (ASM-9).  Read directly here -- the
    same active-object read the assembly panels use -- so this
    module keeps its registry-only dependency."""
    try:
        toggle = _Registry.toggle("assembly_tools")
        if toggle is not None and not _param_group().GetBool(
                toggle["param"], toggle.get("default", True)):
            return False
    except Exception:
        pass
    try:
        import FreeCADGui as Gui

        gui_doc = Gui.ActiveDocument
        view = gui_doc.ActiveView if gui_doc is not None else None
        obj = view.getActiveObject("assembly") \
            if view is not None else None
        if obj is None or not obj.isDerivedFrom(
                "Assembly::AssemblyObject"):
            return False
        try:
            return bool(obj.ViewObject.isInEditMode())
        except Exception:
            return True
    except Exception:
        return False


def current_mode():
    """ "sketch" while a sketch is in edit, "assembly" while an
    assembly is in edit (ASM-9), else "feature".  Sketch edit
    switches the active workbench away from Modern Display
    (probed 2026-12-11), so the mode is read from the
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
    if _assembly_in_edit():
        return "assembly"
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
    # Registry short label first (the strip's labels; no internal
    # command names in button text or tooltips).
    entry = _Registry.command(command)
    if entry is not None and entry.get("label"):
        return entry["label"]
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
        import ModernDisplayPanelBase as _PanelBase
        _PanelBase.visible_refusal(
            "That tool could not be opened (%s)." % exc)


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

            class _PickerFilter(QtCore.QObject):
                """Mouse handling for the Add… picker: click or
                right-click a row pins/unpins it and the picker
                stays open (Neal's shown-subset model).  The
                release is consumed too, or QMenu would trigger
                the action a second time on mouse-up."""

                def __init__(self, bar):
                    super().__init__(bar)
                    self._bar = bar
                    self._pressed_command = None

                def eventFilter(self, obj, event):
                    if event.type() not in (
                            QtCore.QEvent.MouseButtonPress,
                            QtCore.QEvent.MouseButtonRelease):
                        return False
                    if event.button() not in (
                            QtCore.Qt.LeftButton,
                            QtCore.Qt.RightButton):
                        return False
                    action = None
                    try:
                        action = obj.actionAt(event.pos())
                    except Exception:
                        action = None
                    command = (action.data()
                               if action is not None else None)
                    if not command:
                        self._pressed_command = None
                        return False
                    if event.type() == QtCore.QEvent.MouseButtonPress:
                        self._pressed_command = command
                        self._bar._toggle_picker_command(command)
                    elif self._pressed_command != command:
                        self._pressed_command = None
                        return False
                    else:
                        self._pressed_command = None
                    return True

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
                    self._status_message = None
                    self._status_mode = None
                    outer = QtWidgets.QVBoxLayout(self)
                    outer.setContentsMargins(6, 4, 6, 4)
                    outer.setSpacing(4)
                    # Eight per row: a full 16-tool subset wraps
                    # instead of forcing a screen-wide bar.
                    self._grid = QtWidgets.QGridLayout()
                    self._grid.setSpacing(4)
                    outer.addLayout(self._grid)
                    hint_row = QtWidgets.QHBoxLayout()
                    hint_row.setSpacing(4)
                    self._hint = QtWidgets.QLabel("", self)
                    self._hint.setObjectName("ModernQuickBarHint")
                    self._hint.setWordWrap(True)
                    self._hint.setMaximumWidth(560)
                    hint_row.addWidget(self._hint, 1)
                    self._add_button = QtWidgets.QPushButton(
                        "Add…", self)
                    self._add_button.setObjectName(
                        "ModernQuickBarAdd")
                    self._add_button.setToolTip(
                        "Pin or unpin tools for this view. "
                        "Every registered command is listed.")
                    self._add_button.clicked.connect(
                        lambda _checked=False: self._show_picker())
                    hint_row.addWidget(self._add_button)
                    self._undo_button = QtWidgets.QPushButton(
                        "Undo", self)
                    self._undo_button.setObjectName(
                        "ModernQuickBarUndo")
                    self._undo_button.setToolTip(
                        "Restore the previous command set.")
                    self._undo_button.clicked.connect(
                        lambda _checked=False: self._on_undo())
                    hint_row.addWidget(self._undo_button)
                    reset = QtWidgets.QPushButton("Reset", self)
                    reset.setObjectName("ModernQuickBarReset")
                    reset.setToolTip(
                        "Restore this view's default command set. "
                        "Undo can bring your set back.")
                    reset.clicked.connect(self._on_reset)
                    hint_row.addWidget(reset)
                    close = QtWidgets.QPushButton("×", self)
                    close.setObjectName("ModernQuickBarClose")
                    close.setToolTip("Close the quick bar (Esc).")
                    close.clicked.connect(lambda: hide_quick_bar())
                    hint_row.addWidget(close)
                    outer.addLayout(hint_row)
                    self._picker_menu = QtWidgets.QMenu(self)
                    self._picker_menu.setObjectName(
                        "ModernQuickBarPickerMenu")
                    self._picker_menu.setToolTipsVisible(True)
                    self._picker_filter = _PickerFilter(self)
                    self._picker_menu.installEventFilter(
                        self._picker_filter)
                    self._picker_actions = {}
                    self._picker_hint_action = None
                    self.setStyleSheet(
                        "#ModernQuickBar { border: 1px solid palette("
                        "mid); border-radius: 6px; background: "
                        "palette(window); }")

                # -- content -------------------------------------------
                def _default_hint(self):
                    return (
                        "%s commands — Add… for all tools, "
                        "right-click to remove"
                        % ("Sketch" if self._mode == "sketch"
                           else "Feature"))

                def _refresh_hint(self):
                    state = undo_state(self._mode)
                    if state is not None:
                        self._hint.setText(state[1])
                    elif (self._status_message
                            and self._status_mode == self._mode):
                        self._hint.setText(self._status_message)
                    else:
                        self._hint.setText(self._default_hint())
                    self._undo_button.setVisible(state is not None)

                def _set_status(self, message):
                    self._status_message = message
                    self._status_mode = self._mode
                    self._refresh_hint()
                    self.adjustSize()

                def clear_transient_status(self):
                    self._status_message = None
                    self._status_mode = None

                def status_text(self):
                    return self._hint.text()

                def rebuild(self, mode):
                    self._mode = mode
                    while self._grid.count():
                        item = self._grid.takeAt(0)
                        widget = item.widget()
                        if widget is not None:
                            widget.hide()
                            widget.deleteLater()
                    self._buttons = {}
                    for index, command in enumerate(
                            visible_commands_for_mode(mode)):
                        label = _command_label(command)
                        button = _BarButton(label, self, command)
                        button.setObjectName(
                            "ModernQuickBar_" + command)
                        button.setProperty("modernCommand", command)
                        icon = _command_icon(command)
                        if icon is not None:
                            button.setIcon(icon)
                        button.setToolTip(
                            "Run %s. Right-click to remove it "
                            "from the bar." % label)
                        button.clicked.connect(
                            lambda _c=False, cmd=command:
                                self._on_run(cmd))
                        self._grid.addWidget(
                            button, index // 8, index % 8)
                        self._buttons[command] = button
                    self._refresh_hint()
                    self.adjustSize()
                    if self.isVisible():
                        _clamp_to_screen(self, self.pos())

                def commands_shown(self):
                    return list(self._buttons.keys())

                def button_for(self, command):
                    return self._buttons.get(command)

                def picker_menu(self):
                    return self._picker_menu

                def picker_action(self, command):
                    return self._picker_actions.get(command)

                def picker_visible(self):
                    try:
                        return self._picker_menu.isVisible()
                    except Exception:
                        return False

                def hide_picker(self):
                    try:
                        self._picker_menu.hide()
                    except Exception:
                        pass

                # -- Add… picker ---------------------------------------
                def _picker_tooltip(self, command, shown):
                    label = _command_label(command)
                    if shown:
                        return ("Click or right-click to unpin %s "
                                "from this view." % label)
                    if not command_available(command):
                        toggle_label = off_toggle_label(command)
                        return ("%s is off — turn on %s in strip "
                                "Settings to pin it."
                                % (label, toggle_label))
                    return ("Click or right-click to pin %s to "
                            "this view." % label)

                def _refresh_picker_actions(self):
                    shown = set(commands_for_mode(self._mode))
                    for command, action in (
                            self._picker_actions.items()):
                        is_shown = command in shown
                        action.setChecked(is_shown)
                        action.setEnabled(
                            is_shown or command_available(command))
                        action.setToolTip(
                            self._picker_tooltip(command, is_shown))
                    if self._picker_hint_action is not None:
                        state = undo_state(self._mode)
                        if state is not None:
                            text = state[1]
                        elif (self._status_message
                                and self._status_mode == self._mode):
                            text = self._status_message
                        elif len(shown) >= MAX_COMMANDS:
                            text = ("Quick bar is full (%d tools) — "
                                    "unpin one to add another"
                                    % MAX_COMMANDS)
                        else:
                            text = ("Click or right-click to "
                                    "pin/unpin — saved immediately")
                        self._picker_hint_action.setText(text)

                def _rebuild_picker(self):
                    menu = self._picker_menu
                    menu.clear()
                    self._picker_actions = {}
                    self._picker_hint_action = menu.addAction("")
                    self._picker_hint_action.setEnabled(False)
                    shown = set(commands_for_mode(self._mode))
                    for group, entries in (
                            _Registry.quickbar_picker_groups(
                                self._mode)):
                        submenu = menu.addMenu(group)
                        submenu.setObjectName(
                            "ModernQuickBarPicker_"
                            + re.sub(r"[^A-Za-z0-9]+", "_", group))
                        submenu.setToolTipsVisible(True)
                        submenu.installEventFilter(
                            self._picker_filter)
                        for label, command in entries:
                            action = submenu.addAction(label)
                            action.setObjectName(
                                "ModernQuickBarPicker_" + command)
                            action.setData(command)
                            action.setCheckable(True)
                            icon = _command_icon(command)
                            if icon is not None:
                                action.setIcon(icon)
                            action.triggered.connect(
                                lambda _checked=False, cmd=command:
                                    self._on_picker_triggered(cmd))
                            self._picker_actions[command] = action
                    self._refresh_picker_actions()

                def _show_picker(self, pos=None):
                    self._rebuild_picker()
                    if pos is None:
                        pos = self._add_button.mapToGlobal(
                            QtCore.QPoint(
                                0, self._add_button.height()))
                    self._picker_menu.popup(pos)
                    return self._picker_menu

                def _record_change(self, previous, message):
                    remember_undo(self._mode, previous, message)
                    self._status_message = message
                    self._status_mode = self._mode
                    self.rebuild(self._mode)
                    self._refresh_picker_actions()
                    App.Console.PrintMessage(
                        "ModernDisplay: quick bar %s\n" % message)

                def _toggle_picker_command(self, command):
                    previous = commands_for_mode(self._mode)
                    label = _command_label(command)
                    if command in previous:
                        if not remove_command_from_mode(
                                self._mode, command):
                            return False
                        self._record_change(
                            previous,
                            "Removed %s from the %s set."
                            % (label, self._mode))
                        return True
                    if not command_available(command):
                        toggle_label = off_toggle_label(command)
                        self._set_status(
                            "%s is off — turn on %s in strip "
                            "Settings to pin it."
                            % (label, toggle_label))
                        self._refresh_picker_actions()
                        return False
                    if len(previous) >= MAX_COMMANDS:
                        self._set_status(
                            "Quick bar is full (%d tools) — "
                            "unpin one to add %s."
                            % (MAX_COMMANDS, label))
                        self._refresh_picker_actions()
                        return False
                    if not add_command_to_mode(self._mode, command):
                        self._set_status(
                            "Could not pin %s to the %s set."
                            % (label, self._mode))
                        self._refresh_picker_actions()
                        return False
                    self._record_change(
                        previous,
                        "Pinned %s to the %s set."
                        % (label, self._mode))
                    return True

                def _on_picker_triggered(self, command):
                    # Keyboard activation: QMenu closes on trigger,
                    # so reopen it — pinning several tools should
                    # not need reopening Add… each time.  Mouse
                    # presses are handled by _PickerFilter and
                    # never reach here.
                    self._toggle_picker_command(command)
                    QtCore.QTimer.singleShot(
                        0, lambda: self._show_picker()
                        if self.isVisible() and quick_bar_enabled()
                        else None)

                # -- actions -------------------------------------------
                def _on_run(self, command):
                    self.hide_picker()
                    hide_quick_bar()
                    _run_command(command)

                def _on_remove(self, command):
                    previous = commands_for_mode(self._mode)
                    label = _command_label(command)
                    if remove_command_from_mode(self._mode, command):
                        self._record_change(
                            previous,
                            "Removed %s from the %s set."
                            % (label, self._mode))
                    else:
                        self._set_status(
                            "%s is not in the %s set."
                            % (label, self._mode))

                def _on_reset(self):
                    previous = commands_for_mode(self._mode)
                    defaults = list(_DEFAULTS[self._mode])
                    if previous == defaults:
                        if undo_state(self._mode) is None:
                            self._set_status(
                                "%s set already uses the defaults."
                                % self._mode.capitalize())
                        return
                    reset_commands(self._mode)
                    self._record_change(
                        previous,
                        "Reset the %s set to defaults."
                        % self._mode)

                def _on_undo(self):
                    if undo_last_change(self._mode) is None:
                        self._set_status(
                            "Nothing to undo in the %s set."
                            % self._mode)
                        return
                    self._status_message = (
                        "Restored the previous %s set." % self._mode)
                    self._status_mode = self._mode
                    self.rebuild(self._mode)
                    self._refresh_picker_actions()
                    App.Console.PrintMessage(
                        "ModernDisplay: quick bar restored the "
                        "previous %s set.\n" % self._mode)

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
                    previous = commands_for_mode(self._mode)
                    label = _command_label(command)
                    if not command_available(command):
                        self._set_status(
                            "%s is off and cannot be pinned yet."
                            % label)
                    elif add_command_to_mode(self._mode, command):
                        self._record_change(
                            previous,
                            "Pinned %s to the %s set."
                            % (label, self._mode))
                    elif command in previous:
                        self._set_status(
                            "%s is already in the %s set."
                            % (label, self._mode))
                    elif len(previous) >= MAX_COMMANDS:
                        self._set_status(
                            "Quick bar is full (%d tools) — "
                            "unpin one to add %s."
                            % (MAX_COMMANDS, label))
                    else:
                        self._set_status(
                            "Could not pin %s to the %s set."
                            % (label, self._mode))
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
    _BAR.hide_picker()
    _BAR.clear_transient_status()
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
            _BAR.hide_picker()
            _BAR.hide()
    except Exception:
        pass


def quick_bar_picker_visible():
    try:
        return _BAR is not None and _BAR.picker_visible()
    except Exception:
        return False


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
                        import ModernDisplayPanelBase as _PanelBase
                        reason = ""
                        panel = _PanelBase.get_active_panel()
                        label = getattr(panel, "status_label", None)
                        if label is not None:
                            reason = label.text().strip()
                        _PanelBase.visible_refusal(
                            "Not ready to confirm yet \u2014 OK is "
                            "greyed. %s" % reason)
                        return False
                    hide_confirmation()
                    btn.click()
                    return True
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "Confirmation failed (%s)." % exc)
        return False
    if context == "sketch":
        hide_confirmation()
        try:
            import ModernDisplaySketch as Sketch

            return bool(Sketch.finish_sketch())
        except Exception as exc:
            import ModernDisplayPanelBase as _PanelBase
            _PanelBase.visible_refusal(
                "The sketch could not be finished (%s)." % exc)
            return False
    hide_confirmation()
    return False


def show_confirmation(pos=None):
    """Show the green check at ``pos`` (default: the cursor) when
    there is something to confirm.  Returns the widget or None."""
    global _CONFIRM, _CONFIRM_CONTEXT
    if not confirm_key_enabled():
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
        teach = QtWidgets.QLabel("Click \u2713 to confirm", widget)
        teach.setObjectName("ModernQuickConfirmTeach")
        row.addWidget(teach)
        ok = QtWidgets.QPushButton("\u2713", widget)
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
    """True when this S/D keypress is ours to take: that key's
    own switch on (R-13 split), no Ctrl/Alt/Meta, focus not in
    a text field, no modal dialog, and (for D) something to
    confirm.  Shared by the ShortcutOverride claim and the
    KeyPress handler so the two can never disagree."""
    from PySide import QtCore

    key = event.key()
    if key == QtCore.Qt.Key_S:
        if not quick_bar_enabled():
            return False
    elif key == QtCore.Qt.Key_D:
        if not confirm_key_enabled():
            return False
    else:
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
    dismisses either.  Each key answers to its own switch
    (R-13 split).  Returns True when the key was consumed."""
    from PySide import QtCore

    key = event.key()
    if key == QtCore.Qt.Key_Escape:
        if quick_bar_picker_visible():
            # Esc closes the picker first; the bar stays up.
            _BAR.hide_picker()
            return True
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
        if not quick_bar_enabled():
            return False
        if quick_bar_visible():
            hide_quick_bar()
        else:
            show_quick_bar()
        return True
    # D: only with its switch on and something to confirm.
    if not confirm_key_enabled():
        return False
    if confirmation_context() is None:
        return False
    show_confirmation()
    return True


def install_quick_bar():
    """Install the S/D key filter once per session (GUI only).
    The filter stays installed; each key's persisted switch
    gates whether it acts, so turning a switch off restores
    that key exactly."""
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
