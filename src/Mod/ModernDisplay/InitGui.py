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
toggled off from the same menu; the toggle is a persisted parameter.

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
        # Command classes live in ModernDisplayCmd (a normally-imported
        # module): classes defined in this file are NOT visible from its
        # methods, see the note at the top.
        import ModernDisplayCmd
        import ModernDisplayGuided
        import ModernDisplaySketch
        import ModernDisplayVersions
        import ModernDisplayMacros
        import ModernDisplayForm

        Gui.addCommand(
            "ModernDisplay_ApplyPack", ModernDisplayCmd.ApplyPackCommand()
        )
        Gui.addCommand(
            "ModernDisplay_ApplyAlternativeNav",
            ModernDisplayCmd.ApplyAlternativeNavCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_RevertToStock",
            ModernDisplayCmd.RevertToStockCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_ApplyRibbonLayout",
            ModernDisplayCmd.ApplyRibbonLayoutCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_RevertRibbonLayout",
            ModernDisplayCmd.RevertRibbonLayoutCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_ApplyPieMenuPresets",
            ModernDisplayCmd.ApplyPieMenuPresetsCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_RevertPieMenuPresets",
            ModernDisplayCmd.RevertPieMenuPresetsCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_ApplySearchBarDefaults",
            ModernDisplayCmd.ApplySearchBarDefaultsCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_RevertSearchBarDefaults",
            ModernDisplayCmd.RevertSearchBarDefaultsCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_ToggleSelectionSwitching",
            ModernDisplayCmd.ToggleSelectionSwitchingCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_CommandPalette",
            ModernDisplayCmd.CommandPaletteCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_WarmSearchBarCache",
            ModernDisplayCmd.WarmSearchBarCacheCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_ShowTaskStrip",
            ModernDisplayCmd.ShowTaskStripCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_HideTaskStrip",
            ModernDisplayCmd.HideTaskStripCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_ShowTimelineStrip",
            ModernDisplayCmd.ShowTimelineStripCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_HideTimelineStrip",
            ModernDisplayCmd.HideTimelineStripCommand(),
        )
        Gui.addCommand(
            "ModernDisplay_ToggleComboView",
            ModernDisplayCmd.ToggleComboViewCommand(),
        )
        Gui.addCommand(
            "Modern_Extrude",
            ModernDisplayGuided.ModernExtrudeCommand(),
        )
        Gui.addCommand(
            "Modern_Revolve",
            ModernDisplayGuided.ModernRevolveCommand(),
        )
        Gui.addCommand(
            "Modern_Pocket",
            ModernDisplayGuided.ModernPocketCommand(),
        )
        Gui.addCommand(
            "Modern_Hole",
            ModernDisplayGuided.ModernHoleCommand(),
        )
        Gui.addCommand(
            "Modern_Fillet",
            ModernDisplayGuided.ModernFilletCommand(),
        )
        Gui.addCommand(
            "Modern_Chamfer",
            ModernDisplayGuided.ModernChamferCommand(),
        )
        Gui.addCommand(
            "Modern_Shell",
            ModernDisplayGuided.ModernShellCommand(),
        )
        Gui.addCommand(
            "Modern_Pattern",
            ModernDisplayGuided.ModernPatternCommand(),
        )
        Gui.addCommand(
            "Modern_Mirror",
            ModernDisplayGuided.ModernMirrorCommand(),
        )
        Gui.addCommand(
            "Modern_Loft",
            ModernDisplayGuided.ModernLoftCommand(),
        )
        Gui.addCommand(
            "Modern_Sweep",
            ModernDisplayGuided.ModernSweepCommand(),
        )
        Gui.addCommand(
            "Modern_OffsetPlane",
            ModernDisplayGuided.ModernOffsetPlaneCommand(),
        )
        Gui.addCommand(
            "Modern_SplitBody",
            ModernDisplayGuided.ModernSplitBodyCommand(),
        )
        Gui.addCommand(
            "Modern_CreateSketch",
            ModernDisplaySketch.ModernCreateSketchCommand(),
        )
        Gui.addCommand(
            "Modern_Dimension",
            ModernDisplaySketch.ModernDimensionCommand(),
        )
        Gui.addCommand(
            "Modern_ToggleDimensionDriving",
            ModernDisplaySketch.ModernToggleDimensionDrivingCommand(),
        )
        Gui.addCommand(
            "Modern_Line",
            ModernDisplaySketch.ModernLineCommand(),
        )
        Gui.addCommand(
            "Modern_Rectangle",
            ModernDisplaySketch.ModernRectangleCommand(),
        )
        Gui.addCommand(
            "Modern_Point",
            ModernDisplaySketch.ModernPointCommand(),
        )
        Gui.addCommand(
            "Modern_MidpointLine",
            ModernDisplaySketch.ModernMidpointLineCommand(),
        )
        Gui.addCommand(
            "Modern_Circle",
            ModernDisplaySketch.ModernCircleCommand(),
        )
        Gui.addCommand(
            "Modern_Arc",
            ModernDisplaySketch.ModernArcCommand(),
        )
        Gui.addCommand(
            "Modern_Ellipse",
            ModernDisplaySketch.ModernEllipseCommand(),
        )
        Gui.addCommand(
            "Modern_Slot",
            ModernDisplaySketch.ModernSlotCommand(),
        )
        Gui.addCommand(
            "Modern_Polygon",
            ModernDisplaySketch.ModernPolygonCommand(),
        )
        Gui.addCommand(
            "Modern_Text",
            ModernDisplaySketch.ModernTextCommand(),
        )
        Gui.addCommand(
            "Modern_Spline",
            ModernDisplaySketch.ModernSplineCommand(),
        )
        Gui.addCommand(
            "Modern_Trim",
            ModernDisplaySketch.ModernTrimCommand(),
        )
        Gui.addCommand(
            "Modern_Extend",
            ModernDisplaySketch.ModernExtendCommand(),
        )
        Gui.addCommand(
            "Modern_Break",
            ModernDisplaySketch.ModernBreakCommand(),
        )
        Gui.addCommand(
            "Modern_Offset",
            ModernDisplaySketch.ModernOffsetCommand(),
        )
        # S11: the sketch Fillet/Chamfer register as
        # Modern_SketchFillet / Modern_SketchChamfer — the guided
        # solid Fillet/Chamfer (P6c/P6d) already own Modern_Fillet
        # / Modern_Chamfer, and a duplicate registration made
        # Gui.runCommand run the guided panel instead.
        Gui.addCommand(
            "Modern_SketchFillet",
            ModernDisplaySketch.ModernFilletCommand(),
        )
        Gui.addCommand(
            "Modern_SketchChamfer",
            ModernDisplaySketch.ModernChamferCommand(),
        )
        # S12: Mirror / Patterns / Move / Scale / Copy register
        # under the Modern_Sketch* prefix — the guided solid
        # Mirror (P10c) and Pattern (P10b) already own
        # Modern_Mirror / Modern_Pattern (the S11 precedent).
        Gui.addCommand(
            "Modern_SketchMirror",
            ModernDisplaySketch.ModernSketchMirrorCommand(),
        )
        Gui.addCommand(
            "Modern_SketchRectPattern",
            ModernDisplaySketch.ModernSketchRectPatternCommand(),
        )
        Gui.addCommand(
            "Modern_SketchCircPattern",
            ModernDisplaySketch.ModernSketchCircPatternCommand(),
        )
        Gui.addCommand(
            "Modern_SketchMove",
            ModernDisplaySketch.ModernSketchMoveCommand(),
        )
        Gui.addCommand(
            "Modern_SketchScale",
            ModernDisplaySketch.ModernSketchScaleCommand(),
        )
        Gui.addCommand(
            "Modern_SketchCopy",
            ModernDisplaySketch.ModernSketchCopyCommand(),
        )
        Gui.addCommand(
            "Modern_SketchProject",
            ModernDisplaySketch.ModernSketchProjectCommand(),
        )
        Gui.addCommand(
            "Modern_SketchCentreline",
            ModernDisplaySketch.ModernCentrelineCommand(),
        )
        # SK-H1: one-click cleanup of extra constraints (the
        # palette button and this command invoke the same manager
        # entry point).
        Gui.addCommand(
            "Modern_SketchCleanup",
            ModernDisplaySketch.SketchCleanupCommand(),
        )
        # F15: local version history (Versions panel over local git).
        Gui.addCommand(
            "Modern_Versions",
            ModernDisplayVersions.VersionsCommand(),
        )
        # F16: Macros & automation (record guided-panel steps, replay).
        Gui.addCommand(
            "Modern_Macros",
            ModernDisplayMacros.MacrosCommand(),
        )
        # F19: Form tools surfaced in the modern mode (guided panel
        # over the vendored Forms workbench; strip "Form tools"
        # toggle is the D8 off-switch).
        Gui.addCommand(
            "Modern_Form",
            ModernDisplayForm.FormCommand(),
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
        # A2.1 — palette hotkey: bind Ctrl+K only when the user has no
        # binding for the palette command yet.
        try:
            import ModernDisplayPalette as Palette

            Palette.ensure_palette_hotkey()
        except Exception as exc:
            App.Console.PrintWarning(
                "ModernDisplay: palette hotkey could not be set "
                "(%s)\n" % exc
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
        # Menu only for now — no toolbar/widget code until piece (b).
        self.appendMenu(
            "Modern Display",
            [
                "Modern_Extrude",
                "Modern_Revolve",
                "Modern_Pocket",
                "Modern_Hole",
                "Modern_Fillet",
                "Modern_Chamfer",
                "Modern_Shell",
                "Modern_Pattern",
                "Modern_Mirror",
                "Modern_Loft",
                "Modern_Sweep",
                "Modern_OffsetPlane",
                "Modern_SplitBody",
                "Modern_Form",
                "Modern_CreateSketch",
                "Modern_Dimension",
                "Modern_ToggleDimensionDriving",
                "Modern_Line",
                "Modern_Rectangle",
                "Modern_Point",
                "Modern_MidpointLine",
                "Modern_Circle",
                "Modern_Arc",
                "Modern_Ellipse",
                "Modern_Slot",
                "Modern_Polygon",
                "Modern_Text",
                "Modern_Spline",
                "Modern_Trim",
                "Modern_Extend",
                "Modern_Break",
                "Modern_Offset",
                "Modern_SketchFillet",
                "Modern_SketchChamfer",
                "Modern_SketchMirror",
                "Modern_SketchRectPattern",
                "Modern_SketchCircPattern",
                "Modern_SketchMove",
                "Modern_SketchScale",
                "Modern_SketchCopy",
                "Modern_SketchProject",
                "Modern_SketchCentreline",
                "Separator",
                "ModernDisplay_ApplyPack",
                "ModernDisplay_ApplyAlternativeNav",
                "ModernDisplay_RevertToStock",
                "Separator",
                "ModernDisplay_ApplyRibbonLayout",
                "ModernDisplay_RevertRibbonLayout",
                "Separator",
                "ModernDisplay_ApplyPieMenuPresets",
                "ModernDisplay_RevertPieMenuPresets",
                "ModernDisplay_ApplySearchBarDefaults",
                "ModernDisplay_RevertSearchBarDefaults",
                "ModernDisplay_WarmSearchBarCache",
                "Separator",
                "ModernDisplay_CommandPalette",
                "Separator",
                "ModernDisplay_ToggleSelectionSwitching",
                "Separator",
                "ModernDisplay_ShowTaskStrip",
                "ModernDisplay_HideTaskStrip",
                "ModernDisplay_ShowTimelineStrip",
                "ModernDisplay_HideTimelineStrip",
                "ModernDisplay_ToggleComboView",
            ],
        )

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(ModernDisplayWorkbench())
