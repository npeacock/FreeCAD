# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay workbench — pieces (d) + (a) + (c) + (b) of the Modern display layer,
plus UI/UX tranche A: A0a in-session ribbon apply, A0b persisted-toggle
repair, A1 status-bar selection info, A2.1 stock-independent command
palette (Ctrl+K), A2.2 SearchBar cache warming, A5a selection contract,
A4 task strip.

Gui-layer only: a Python workbench + preference pack (d), a Modern-style
ribbon layout for FreeCAD-Ribbon (a, data + import command only — no ribbon
widget code), and contextual tools (c): PieMenu presets + SearchBar
defaults as data, and selection-driven ribbon switching via a
SelectionSingleton observer that activates the workbench owning the
selected object's tools — plus the timeline strip (b): a bottom dock
listing the active Body's features, drag-to-move the Tip, suppress /
set-tip / edit per row.  No App changes, no C++.

Loading this workbench changes NOTHING except installing the selection
observer (piece (c)) and the status-bar selection observer (A1): the preference pack applies only via "Apply Modern
Display preferences"; the ribbon layout only via "Apply Modern Ribbon
Layout"; the PieMenu preset / SearchBar defaults only via their own
commands.  Selection-driven switching is ON by default once this
workbench has been activated (it is the piece-(c) behaviour, repaired
to ON on activation when it was never explicitly set — A0b), and can be
toggled off in Settings (the one home for every switch, R-13;
also in the menu as "Modern Display settings"); the toggle is a
persisted parameter.  First activation also shows a one-time
welcome banner in the strip teaching S / D / Ctrl+K (R-13).

NOTE ON NAMES: FreeCAD execs this file in the InitGui loader's scope, so
module-level names defined here are NOT visible inside method or class
bodies (they resolve against the loader's globals, not this file's).
This file therefore keeps no module-level helpers at all: every method
imports ModernDisplayCmd locally and computes paths from that module's
__file__.  Do not reintroduce a module-level _cmd/_helper — it will raise
NameError at workbench load.
"""

import FreeCAD as App
import FreeCADGui as Gui


class ModernDisplayWorkbench(Gui.Workbench):
    MenuText = "Modern Display"
    ToolTip = "Modern-style display layer (navigation/selection defaults)"

    def __init__(self):
        # Icon path from the logic module's file location (no os import:
        # keep this file free of module-level helpers, see note above).
        import ModernDisplayCmd

        mod_file = ModernDisplayCmd.__file__
        addon_dir = mod_file.rsplit("/", 1)[0]
        self.__class__.Icon = addon_dir + "/Resources/ModernDisplay.svg"

    def Initialize(self):
        # Command classes live in ModernDisplayCommands (a
        # normally-imported module, re-exported by ModernDisplayCmd):
        # classes defined in this file are NOT visible from its
        # methods, see the note at the top.
        import importlib

        import ModernDisplayCmd
        import ModernDisplayRegistry as Registry

        # R-3: every command registers from the leaf registry --
        # name, owning module, and class stated once there, not
        # restated here.  Modules resolve by name at runtime; the
        # registry itself imports nothing.
        for _name, _module, _cls in Registry.registrations():
            Gui.addCommand(
                _name,
                getattr(importlib.import_module(_module), _cls)(),
            )
        # A0b — persisted-toggle trap: a stale False in a reused profile
        # must not silently gate the switch off.  Repair (and log) the
        # state before installing the observer.
        ModernDisplayCmd.ensure_selection_switching_default()
        # Selection-driven switching (piece (c)): install the observer
        # once, on first activation of this workbench.  It stays
        # installed for the session; the persisted
        # Mod/ModernDisplay/SelectionSwitching parameter gates whether
        # it acts (default ON).  Ribbon has no tab API other than
        # workbench activation, so the observer switches tabs by
        # activating the owning workbench — see ModernDisplayCmd.
        ModernDisplayCmd.install_selection_observer()
        # F6b — drag-face editing: install the drag manager once, on
        # first activation of this workbench. It stays installed for
        # the session; the persisted Mod/ModernDisplay/Instant3D
        # parameter gates whether it acts (default ON).
        ModernDisplayCmd.install_drag_manager()
        # F13 — delete protection: install the delete-guard document
        # observer once, on first activation of this workbench. It
        # stays installed for the session; the persisted
        # Mod/ModernDisplay/DeleteGuard parameter gates whether it
        # acts (default ON), and it only warns in Modern Display mode
        # (Q-H5 carried default).
        ModernDisplayCmd.install_delete_guard()
        # F18 — S-key quick bar + D confirmation check: install the
        # key filter once, on first activation of this workbench.
        # It stays installed for the session; the persisted
        # Mod/ModernDisplay/QuickBar parameter gates whether it
        # acts (default ON), and it never steals a key from a text
        # field or a modal dialog.
        try:
            import ModernDisplayQuickBar as QuickBar

            QuickBar.install_quick_bar()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: quick bar could not be installed "
                "(%s)\n" % exc
            )
        # A1 — status-bar selection info: install the readout observer
        # (global, survives workbench switches; re-installed here on
        # every activation, so it survives a restart too).
        ModernDisplayCmd.install_statusbar_observer()
        # R-17 — Ctrl+K belongs to the native palette command
        # alone; retire the Python handler (and clean up a
        # profile that still carries its shortcut) so the
        # first press after a workbench switch is not
        # swallowed by two handlers claiming the key.
        try:
            import ModernDisplayPalette as Palette

            Palette.retire_python_palette_hotkey()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: old palette hotkey could not be "
                "retired (%s)\n" % exc
            )
        # A4 — task strip (top dock): re-created and placed on EVERY
        # activation (E2 pattern — a runtime dock is not restored by Qt).
        try:
            import ModernDisplayTaskStrip as TaskStrip

            TaskStrip.ensure_task_strip_dock()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: task strip could not be created "
                "(%s)\n" % exc
            )
        # Timeline strip (piece (b)): a runtime-added dock is NOT
        # restored by Qt on a fresh launch (E2), so the workbench
        # re-creates and places it on EVERY activation.
        try:
            import ModernDisplayTimeline as Timeline

            Timeline.ensure_timeline_dock()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: timeline strip could not be created "
                "(%s)\n" % exc
            )
        # Sketch Palette (piece S1): a runtime-added dock is NOT
        # restored by Qt on a fresh launch (E2), so the workbench
        # re-creates it on EVERY activation; the palette itself stays
        # hidden until a sketch enters edit.
        try:
            import ModernDisplaySketch as Sketch

            Sketch.ensure_sketch_palette_dock()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: sketch palette could not be created "
                "(%s)\n" % exc
            )
        # UI-1 -- modern chrome layout: apply the full-chrome
        # takeover on activation only when its switch is on
        # (default off; off changes nothing here).
        try:
            import ModernDisplayChrome as Chrome

            Chrome.ensure_chrome()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: modern chrome could not be "
                "applied (%s)\n" % exc
            )
        # Menu only for now — no toolbar/widget code until piece (b).
        # R-3: the menu list derives from the registry (Versions /
        # Macros / Clean-up included -- they were missing here).
        self.appendMenu("Modern Display", Registry.menu_commands())

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(ModernDisplayWorkbench())
