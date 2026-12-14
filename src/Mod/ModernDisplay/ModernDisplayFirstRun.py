# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay first-run teaching + key map (R-13).

Gui-layer Python only.  Activating the workbench installs a lot
at once -- strip, timeline, selection switching, drag-face
editing, the delete guard, the S/D keys, Ctrl+K, the status-bar
readout -- and before R-13 none of it was taught anywhere a new
user would look.  This module owns the teaching surfaces:

* a one-time welcome banner in the task strip (rendered by
  ModernDisplayTaskStrip from ``banner_text()``; dismissing it
  persists ``FirstRunShown`` so it shows exactly once), and
* the key-map dialog (``open_key_map``): the key map plus a
  plain-words summary of what activation set up and where the
  switches live.  Re-openable any time from the Settings home
  or the Modern Display menu.

D8: the ``first_run_teaching`` registry toggle (default ON)
governs the banner only.  Off never shows the banner, which
restores the earlier silent first run exactly; the key map
stays reachable either way, because teaching you can ask for
is not behaviour imposed on you.

Layering: Gui Python; imports FreeCAD App (parameters) and the
leaf registry at module level, Qt lazily inside the dialog
builder.  Nothing here imports the panels it describes.
"""

import FreeCAD as App

import ModernDisplayRegistry as _Registry

PARAM_GROUP = _Registry.PARAM_GROUP
TEACHING_KEY = _Registry.toggle("first_run_teaching")["param"]
SHOWN_KEY = "FirstRunShown"

_DIALOG = None


def _param_group():
    return App.ParamGet(PARAM_GROUP)


def teaching_enabled():
    """First-run welcome on/off (persisted, default ON)."""
    try:
        return bool(_param_group().GetBool(TEACHING_KEY, True))
    except Exception:
        return True


def set_teaching(enabled):
    """Set the first-run welcome toggle and persist it (D8).
    Off hides the banner (the strip poll follows this) and it
    never appears again unless turned back on before it was
    dismissed; the key map stays in Settings and the menu."""
    _param_group().SetBool(TEACHING_KEY, bool(enabled))
    App.saveParameter()
    App.Console.PrintMessage(
        "ModernDisplay: first-run welcome %s.\n"
        % ("ON" if enabled else "OFF"))
    return bool(enabled)


def first_run_shown():
    """True once the welcome banner has been dismissed."""
    try:
        return bool(_param_group().GetBool(SHOWN_KEY, False))
    except Exception:
        return False


def mark_first_run_shown():
    """Persist that the welcome was shown and dismissed, so it
    shows exactly once across restarts."""
    _param_group().SetBool(SHOWN_KEY, True)
    App.saveParameter()
    return True


def should_show_banner():
    """The banner shows on first run only: teaching on and not
    yet dismissed."""
    return teaching_enabled() and not first_run_shown()


def banner_text():
    """The one-time welcome banner: the three keys and where
    the switches live, in plain words."""
    return (
        "Welcome to Modern Display.  S opens a quick bar of "
        "your tools at the cursor; D raises the \u2713 confirm "
        "check while a panel is open; Ctrl+K searches every "
        "tool by name.  Every switch lives in Settings (right "
        "end of the tool row) \u2014 turning one off restores "
        "the earlier behaviour.")


# The key map: (keys, what it does).  Plain words, no internal
# names; the dialog renders exactly this table.
KEY_MAP = (
    ("S", "Quick bar of your tools at the cursor. Add\u2026 "
          "pins or unpins tools for each view; right-click a "
          "shown tool to remove it."),
    ("D", "While a panel is open or a sketch is in edit, "
          "raises the \u2713 confirm check at the cursor \u2014 "
          "click \u2713 to confirm without travelling back to "
          "the panel."),
    ("Ctrl+K", "Command palette: type a few letters to find "
               "any tool, Enter runs the top result, Esc "
               "closes."),
    ("Esc", "Dismisses the quick bar or the \u2713 check; "
            "closes the palette."),
    ("Double-click a feature",
     "In the tree or the timeline, opens its guided edit "
     "panel."),
    ("Right-click a shown tool",
     "In the strip, removes it from the shown tools; "
     "right-click a tool under More to pin it."),
)

SETUP_SUMMARY = (
    "What turning on Modern Display set up:\n"
    "\u2022 The task strip (top): your shown tools, More for "
    "the rest, and Settings \u2014 the one home for every "
    "switch.\n"
    "\u2022 The timeline (bottom): the active body's features "
    "in order; make an earlier feature current to roll back, "
    "double-click to edit.\n"
    "\u2022 Selection switching: selecting a sketch or a solid "
    "shows the matching tools.\n"
    "\u2022 Drag-face editing: dragging a committed feature's "
    "face resizes it live.\n"
    "\u2022 Delete protection: deleting a body other features "
    "depend on warns first.\n"
    "\u2022 The selection readout: the status bar names what "
    "is selected.\n"
    "\u2022 The sketch palette while a sketch is in edit.\n"
    "\n"
    "Every one of these has a switch in Settings, and turning "
    "a switch off restores the earlier behaviour exactly. "
    "Nothing here changes your model until you use a tool.")


def key_map_dialog():
    """The live key-map dialog, or None."""
    return _DIALOG


def open_key_map(parent=None):
    """Show the key map + setup summary (singleton: re-raise
    the existing dialog).  Returns the dialog, or None with no
    GUI.  Reachable from Settings and the menu at any time,
    whatever the first-run toggle says."""
    global _DIALOG
    try:
        import FreeCADGui as Gui
        from PySide import QtCore, QtWidgets
    except Exception:
        return None
    if _DIALOG is not None:
        try:
            # Reuse the one dialog whether it is currently
            # shown or was closed: showEvent re-syncs the
            # teaching checkbox from the persisted toggle.
            _DIALOG.show()
            _DIALOG.raise_()
            _DIALOG.activateWindow()
            return _DIALOG
        except Exception:
            _DIALOG = None
    if parent is None:
        parent = Gui.getMainWindow()
    if parent is None:
        return None

    class KeyMapDialog(QtWidgets.QDialog):
        def __init__(self, parent):
            super().__init__(parent)
            self.setObjectName("ModernKeyMapDialog")
            self.setWindowTitle("Key map and setup summary")
            self.setModal(False)
            self.setMinimumSize(560, 520)
            layout = QtWidgets.QVBoxLayout(self)

            heading = QtWidgets.QLabel(
                "Keys worth knowing", self)
            heading.setObjectName("ModernKeyMapHeading")
            layout.addWidget(heading)

            table = QtWidgets.QTableWidget(
                len(KEY_MAP), 2, self)
            table.setObjectName("ModernKeyMapTable")
            table.setHorizontalHeaderLabels(["Key", "What it does"])
            table.verticalHeader().setVisible(False)
            table.setEditTriggers(
                QtWidgets.QAbstractItemView.NoEditTriggers)
            table.setSelectionMode(
                QtWidgets.QAbstractItemView.NoSelection)
            for row, (keys, what) in enumerate(KEY_MAP):
                key_item = QtWidgets.QTableWidgetItem(keys)
                what_item = QtWidgets.QTableWidgetItem(what)
                table.setItem(row, 0, key_item)
                table.setItem(row, 1, what_item)
            table.horizontalHeader().setStretchLastSection(True)
            table.resizeColumnsToContents()
            table.resizeRowsToContents()
            layout.addWidget(table)

            summary = QtWidgets.QLabel(SETUP_SUMMARY, self)
            summary.setObjectName("ModernKeyMapSummary")
            summary.setWordWrap(True)
            layout.addWidget(summary)

            # Never-show-again, stated as the positive switch it
            # is: unchecking is the first-run toggle going off.
            self.teaching_check = QtWidgets.QCheckBox(
                "Show the welcome banner on first run", self)
            self.teaching_check.setObjectName(
                "ModernKeyMapTeachingCheck")
            self.teaching_check.setToolTip(
                "The one-time banner in the strip teaching S, "
                "D and Ctrl+K. Off never shows it; this key "
                "map stays in Settings and the menu either way.")
            self.teaching_check.setChecked(teaching_enabled())
            self.teaching_check.toggled.connect(
                lambda checked: set_teaching(bool(checked)))
            layout.addWidget(self.teaching_check)

            buttons = QtWidgets.QHBoxLayout()
            buttons.addStretch(1)
            close = QtWidgets.QPushButton("Close", self)
            close.setObjectName("ModernKeyMapClose")
            close.clicked.connect(self.close)
            buttons.addWidget(close)
            layout.addLayout(buttons)

        def showEvent(self, event):
            # The checkbox follows the persisted toggle, which
            # Settings may have flipped since last show.
            try:
                self.teaching_check.blockSignals(True)
                self.teaching_check.setChecked(teaching_enabled())
                self.teaching_check.blockSignals(False)
            except Exception:
                pass
            super().showEvent(event)

    _DIALOG = KeyMapDialog(parent)
    _DIALOG.show()
    _DIALOG.raise_()
    _DIALOG.activateWindow()
    return _DIALOG
