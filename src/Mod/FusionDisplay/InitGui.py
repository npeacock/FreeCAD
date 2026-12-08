# SPDX-License-Identifier: LGPL-2.1-or-later
"""FusionDisplay workbench — pieces (d) + (a) + (c) + (b) of the Fusion display layer,
plus UI/UX tranche A: A0a in-session ribbon apply, A0b persisted-toggle
repair, A1 status-bar selection info, A2.1 stock-independent command
palette (Ctrl+K), A2.2 SearchBar cache warming, A5a selection contract,
A4 task strip.

Gui-layer only: a Python workbench + preference pack (d), a Fusion-style
ribbon layout for FreeCAD-Ribbon (a, data + import command only — no ribbon
widget code), and contextual tools (c): PieMenu presets + SearchBar
defaults as data, and selection-driven ribbon switching via a
SelectionSingleton observer that activates the workbench owning the
selected object's tools — plus the timeline strip (b): a bottom dock
listing the active Body's features, drag-to-move the Tip, suppress /
set-tip / edit per row.  No App changes, no C++.

Loading this workbench changes NOTHING except installing the selection
observer (piece (c)) and the status-bar selection observer (A1): the preference pack applies only via "Apply Fusion
Display preferences"; the ribbon layout only via "Apply Fusion Ribbon
Layout"; the PieMenu preset / SearchBar defaults only via their own
commands.  Selection-driven switching is ON by default once this
workbench has been activated (it is the piece-(c) behaviour, repaired
to ON on activation when it was never explicitly set — A0b), and can be
toggled off from the same menu; the toggle is a persisted parameter.

NOTE ON NAMES: FreeCAD execs this file in the InitGui loader's scope, so
module-level names defined here are NOT visible inside method or class
bodies (they resolve against the loader's globals, not this file's).
This file therefore keeps no module-level helpers at all: every method
imports FusionDisplayCmd locally and computes paths from that module's
__file__.  Do not reintroduce a module-level _cmd/_helper — it will raise
NameError at workbench load.
"""

import FreeCAD as App
import FreeCADGui as Gui


class FusionDisplayWorkbench(Gui.Workbench):
    MenuText = "Fusion Display"
    ToolTip = "Fusion-style display layer (navigation/selection defaults)"

    def __init__(self):
        # Icon path from the logic module's file location (no os import:
        # keep this file free of module-level helpers, see note above).
        import FusionDisplayCmd

        mod_file = FusionDisplayCmd.__file__
        addon_dir = mod_file.rsplit("/", 1)[0]
        self.__class__.Icon = addon_dir + "/Resources/FusionDisplay.svg"

    def Initialize(self):
        # Command classes live in FusionDisplayCmd (a normally-imported
        # module): classes defined in this file are NOT visible from its
        # methods, see the note at the top.
        import FusionDisplayCmd
        import FusionDisplayGuided
        import FusionDisplaySketch

        Gui.addCommand(
            "FusionDisplay_ApplyPack", FusionDisplayCmd.ApplyPackCommand()
        )
        Gui.addCommand(
            "FusionDisplay_ApplyAlternativeNav",
            FusionDisplayCmd.ApplyAlternativeNavCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_RevertToStock",
            FusionDisplayCmd.RevertToStockCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_ApplyRibbonLayout",
            FusionDisplayCmd.ApplyRibbonLayoutCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_RevertRibbonLayout",
            FusionDisplayCmd.RevertRibbonLayoutCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_ApplyPieMenuPresets",
            FusionDisplayCmd.ApplyPieMenuPresetsCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_RevertPieMenuPresets",
            FusionDisplayCmd.RevertPieMenuPresetsCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_ApplySearchBarDefaults",
            FusionDisplayCmd.ApplySearchBarDefaultsCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_RevertSearchBarDefaults",
            FusionDisplayCmd.RevertSearchBarDefaultsCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_ToggleSelectionSwitching",
            FusionDisplayCmd.ToggleSelectionSwitchingCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_CommandPalette",
            FusionDisplayCmd.CommandPaletteCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_WarmSearchBarCache",
            FusionDisplayCmd.WarmSearchBarCacheCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_ShowTaskStrip",
            FusionDisplayCmd.ShowTaskStripCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_HideTaskStrip",
            FusionDisplayCmd.HideTaskStripCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_ShowTimelineStrip",
            FusionDisplayCmd.ShowTimelineStripCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_HideTimelineStrip",
            FusionDisplayCmd.HideTimelineStripCommand(),
        )
        Gui.addCommand(
            "FusionDisplay_ToggleComboView",
            FusionDisplayCmd.ToggleComboViewCommand(),
        )
        Gui.addCommand(
            "Fusion_Extrude",
            FusionDisplayGuided.FusionExtrudeCommand(),
        )
        Gui.addCommand(
            "Fusion_Revolve",
            FusionDisplayGuided.FusionRevolveCommand(),
        )
        Gui.addCommand(
            "Fusion_Pocket",
            FusionDisplayGuided.FusionPocketCommand(),
        )
        Gui.addCommand(
            "Fusion_Hole",
            FusionDisplayGuided.FusionHoleCommand(),
        )
        Gui.addCommand(
            "Fusion_Fillet",
            FusionDisplayGuided.FusionFilletCommand(),
        )
        Gui.addCommand(
            "Fusion_Chamfer",
            FusionDisplayGuided.FusionChamferCommand(),
        )
        Gui.addCommand(
            "Fusion_Shell",
            FusionDisplayGuided.FusionShellCommand(),
        )
        Gui.addCommand(
            "Fusion_Pattern",
            FusionDisplayGuided.FusionPatternCommand(),
        )
        Gui.addCommand(
            "Fusion_Mirror",
            FusionDisplayGuided.FusionMirrorCommand(),
        )
        Gui.addCommand(
            "Fusion_Loft",
            FusionDisplayGuided.FusionLoftCommand(),
        )
        Gui.addCommand(
            "Fusion_Sweep",
            FusionDisplayGuided.FusionSweepCommand(),
        )
        Gui.addCommand(
            "Fusion_OffsetPlane",
            FusionDisplayGuided.FusionOffsetPlaneCommand(),
        )
        Gui.addCommand(
            "Fusion_SplitBody",
            FusionDisplayGuided.FusionSplitBodyCommand(),
        )
        Gui.addCommand(
            "Fusion_CreateSketch",
            FusionDisplaySketch.FusionCreateSketchCommand(),
        )
        Gui.addCommand(
            "Fusion_Dimension",
            FusionDisplaySketch.FusionDimensionCommand(),
        )
        Gui.addCommand(
            "Fusion_ToggleDimensionDriving",
            FusionDisplaySketch.FusionToggleDimensionDrivingCommand(),
        )
        Gui.addCommand(
            "Fusion_Line",
            FusionDisplaySketch.FusionLineCommand(),
        )
        Gui.addCommand(
            "Fusion_Rectangle",
            FusionDisplaySketch.FusionRectangleCommand(),
        )
        Gui.addCommand(
            "Fusion_Point",
            FusionDisplaySketch.FusionPointCommand(),
        )
        Gui.addCommand(
            "Fusion_MidpointLine",
            FusionDisplaySketch.FusionMidpointLineCommand(),
        )
        Gui.addCommand(
            "Fusion_Circle",
            FusionDisplaySketch.FusionCircleCommand(),
        )
        Gui.addCommand(
            "Fusion_Arc",
            FusionDisplaySketch.FusionArcCommand(),
        )
        Gui.addCommand(
            "Fusion_Ellipse",
            FusionDisplaySketch.FusionEllipseCommand(),
        )
        Gui.addCommand(
            "Fusion_Slot",
            FusionDisplaySketch.FusionSlotCommand(),
        )
        Gui.addCommand(
            "Fusion_Polygon",
            FusionDisplaySketch.FusionPolygonCommand(),
        )
        Gui.addCommand(
            "Fusion_Text",
            FusionDisplaySketch.FusionTextCommand(),
        )
        Gui.addCommand(
            "Fusion_Spline",
            FusionDisplaySketch.FusionSplineCommand(),
        )
        Gui.addCommand(
            "Fusion_Trim",
            FusionDisplaySketch.FusionTrimCommand(),
        )
        Gui.addCommand(
            "Fusion_Extend",
            FusionDisplaySketch.FusionExtendCommand(),
        )
        Gui.addCommand(
            "Fusion_Break",
            FusionDisplaySketch.FusionBreakCommand(),
        )
        Gui.addCommand(
            "Fusion_Offset",
            FusionDisplaySketch.FusionOffsetCommand(),
        )
        # S11: the sketch Fillet/Chamfer register as
        # Fusion_SketchFillet / Fusion_SketchChamfer — the guided
        # solid Fillet/Chamfer (P6c/P6d) already own Fusion_Fillet
        # / Fusion_Chamfer, and a duplicate registration made
        # Gui.runCommand run the guided panel instead.
        Gui.addCommand(
            "Fusion_SketchFillet",
            FusionDisplaySketch.FusionFilletCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchChamfer",
            FusionDisplaySketch.FusionChamferCommand(),
        )
        # S12: Mirror / Patterns / Move / Scale / Copy register
        # under the Fusion_Sketch* prefix — the guided solid
        # Mirror (P10c) and Pattern (P10b) already own
        # Fusion_Mirror / Fusion_Pattern (the S11 precedent).
        Gui.addCommand(
            "Fusion_SketchMirror",
            FusionDisplaySketch.FusionSketchMirrorCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchRectPattern",
            FusionDisplaySketch.FusionSketchRectPatternCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchCircPattern",
            FusionDisplaySketch.FusionSketchCircPatternCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchMove",
            FusionDisplaySketch.FusionSketchMoveCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchScale",
            FusionDisplaySketch.FusionSketchScaleCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchCopy",
            FusionDisplaySketch.FusionSketchCopyCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchProject",
            FusionDisplaySketch.FusionSketchProjectCommand(),
        )
        Gui.addCommand(
            "Fusion_SketchCentreline",
            FusionDisplaySketch.FusionCentrelineCommand(),
        )
        # A0b — persisted-toggle trap: a stale False in a reused profile
        # must not silently gate the switch off.  Repair (and log) the
        # state before installing the observer.
        FusionDisplayCmd.ensure_selection_switching_default()
        # Selection-driven switching (piece (c)): install the observer
        # once, on first activation of this workbench.  It stays
        # installed for the session; the persisted
        # Mod/FusionDisplay/SelectionSwitching parameter gates whether
        # it acts (default ON).  Ribbon has no tab API other than
        # workbench activation, so the observer switches tabs by
        # activating the owning workbench — see FusionDisplayCmd.
        FusionDisplayCmd.install_selection_observer()
        # A1 — status-bar selection info: install the readout observer
        # (global, survives workbench switches; re-installed here on
        # every activation, so it survives a restart too).
        FusionDisplayCmd.install_statusbar_observer()
        # A2.1 — palette hotkey: bind Ctrl+K only when the user has no
        # binding for the palette command yet.
        try:
            import FusionDisplayPalette as Palette

            Palette.ensure_palette_hotkey()
        except Exception as exc:
            App.Console.PrintWarning(
                "FusionDisplay: palette hotkey could not be set "
                "(%s)\n" % exc
            )
        # A4 — task strip (top dock): re-created and placed on EVERY
        # activation (E2 pattern — a runtime dock is not restored by Qt).
        try:
            import FusionDisplayTaskStrip as TaskStrip

            TaskStrip.ensure_task_strip_dock()
        except Exception as exc:
            App.Console.PrintWarning(
                "FusionDisplay: task strip could not be created "
                "(%s)\n" % exc
            )
        # Timeline strip (piece (b)): a runtime-added dock is NOT
        # restored by Qt on a fresh launch (E2), so the workbench
        # re-creates and places it on EVERY activation.
        try:
            import FusionDisplayTimeline as Timeline

            Timeline.ensure_timeline_dock()
        except Exception as exc:
            App.Console.PrintWarning(
                "FusionDisplay: timeline strip could not be created "
                "(%s)\n" % exc
            )
        # Sketch Palette (piece S1): a runtime-added dock is NOT
        # restored by Qt on a fresh launch (E2), so the workbench
        # re-creates it on EVERY activation; the palette itself stays
        # hidden until a sketch enters edit.
        try:
            import FusionDisplaySketch as Sketch

            Sketch.ensure_sketch_palette_dock()
        except Exception as exc:
            App.Console.PrintWarning(
                "FusionDisplay: sketch palette could not be created "
                "(%s)\n" % exc
            )
        # Menu only for now — no toolbar/widget code until piece (b).
        self.appendMenu(
            "Fusion Display",
            [
                "Fusion_Extrude",
                "Fusion_Revolve",
                "Fusion_Pocket",
                "Fusion_Hole",
                "Fusion_Fillet",
                "Fusion_Chamfer",
                "Fusion_Shell",
                "Fusion_Pattern",
                "Fusion_Mirror",
                "Fusion_Loft",
                "Fusion_Sweep",
                "Fusion_OffsetPlane",
                "Fusion_SplitBody",
                "Fusion_CreateSketch",
                "Fusion_Dimension",
                "Fusion_ToggleDimensionDriving",
                "Fusion_Line",
                "Fusion_Rectangle",
                "Fusion_Point",
                "Fusion_MidpointLine",
                "Fusion_Circle",
                "Fusion_Arc",
                "Fusion_Ellipse",
                "Fusion_Slot",
                "Fusion_Polygon",
                "Fusion_Text",
                "Fusion_Spline",
                "Fusion_Trim",
                "Fusion_Extend",
                "Fusion_Break",
                "Fusion_Offset",
                "Fusion_SketchFillet",
                "Fusion_SketchChamfer",
                "Fusion_SketchMirror",
                "Fusion_SketchRectPattern",
                "Fusion_SketchCircPattern",
                "Fusion_SketchMove",
                "Fusion_SketchScale",
                "Fusion_SketchCopy",
                "Fusion_SketchProject",
                "Fusion_SketchCentreline",
                "Separator",
                "FusionDisplay_ApplyPack",
                "FusionDisplay_ApplyAlternativeNav",
                "FusionDisplay_RevertToStock",
                "Separator",
                "FusionDisplay_ApplyRibbonLayout",
                "FusionDisplay_RevertRibbonLayout",
                "Separator",
                "FusionDisplay_ApplyPieMenuPresets",
                "FusionDisplay_RevertPieMenuPresets",
                "FusionDisplay_ApplySearchBarDefaults",
                "FusionDisplay_RevertSearchBarDefaults",
                "FusionDisplay_WarmSearchBarCache",
                "Separator",
                "FusionDisplay_CommandPalette",
                "Separator",
                "FusionDisplay_ToggleSelectionSwitching",
                "Separator",
                "FusionDisplay_ShowTaskStrip",
                "FusionDisplay_HideTaskStrip",
                "FusionDisplay_ShowTimelineStrip",
                "FusionDisplay_HideTimelineStrip",
                "FusionDisplay_ToggleComboView",
            ],
        )

    def GetClassName(self):
        return "Gui::PythonWorkbench"


Gui.addWorkbench(FusionDisplayWorkbench())
