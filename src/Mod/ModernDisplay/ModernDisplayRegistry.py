# SPDX-License-Identifier: LGPL-2.1-or-later
"""ModernDisplay panel / command / toggle registry (R-3).

Leaf module: pure data + pure derivations, no imports at all, so
nothing here can create a dependency cycle.  It must never import
the panels or commands it describes -- consumers resolve the
module/class *names* recorded here at runtime.

Before R-3 the fact "panel X exists, with this command, label,
section, edit kind, icon, toggle" was hand-restated in InitGui
(62 addCommand calls + a second menu list), the strip sections
and default subsets, the quick-bar defaults, the guided-edit
kind map, the reopen map, the icon fallback table, and the
strip Settings toggles -- and the copies had drifted (Pattern /
Mirror / Loft / Sweep had no strip button; Versions / Macros /
Clean-up were missing from the menu; the strip Sketch button ran
a different flow from the menu).  Now each fact is stated once,
here, and InitGui / menu / strip / quick bar / reopen / icons /
Settings derive from it.  The gate asserts coverage: every
registered panel is strip-reachable, and every derived list
names only registered commands.

Entry fields (see ``_c``): command name, owning module + class
names, short label, fallback icon, strip section + order, menu
group + order, guided panel kind + panel class name, feature
TypeIds that re-open in the panel, the D8 toggle that gates the
tool's visibility, and the default shown-subset / quick-bar
membership per mode (Neal's shown-subset model: the strip and
the quick bar show a subset, the overflow / picker reveal the
rest, right-click pins).  R-4: the quick-bar picker groups also
derive here, so every registered command is reachable from the
bar in both modes without a second hand-written list.
"""

# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def _c(name, module, cls, label, icon="", section=None, strip_order=0,
       menu=None, panel=None, panel_cls=None,
       panel_module="ModernDisplayGuided", edit_types=(),
       reopen=False, toggle=None, shown=(), quick=()):
    # ASM-2: a command may sit behind two D8 toggles (the guided
    # joint entry needs Assembly tools AND the guided joint
    # panel); ``toggle`` stays the first for older readers.
    toggles = ((toggle,) if isinstance(toggle, str)
               else tuple(toggle or ()))
    return {
        "name": name,
        "module": module,
        "cls": cls,
        "label": label,
        "icon": icon,
        "section": section,
        "strip_order": strip_order,
        "menu": menu,              # (group, order) or None
        "panel": panel,            # guided panel kind or None
        "panel_cls": panel_cls,    # panel class name
        "panel_module": panel_module,  # module defining panel_cls
        "edit_types": tuple(edit_types),
        # R-11: a panel that re-opens for guided edit although its
        # feature TypeId is shared with another panel (Split Body
        # drives a Pocket, which the Pocket panel also edits --
        # the split is told apart by its Label + UpToFace tool).
        "reopen": bool(reopen),
        "toggle": toggles[0] if toggles else None,
        "toggles": toggles,        # every toggle gating visibility
        "shown": tuple(shown),     # ((mode, order), ...) strip defaults
        "quick": tuple(quick),     # ((mode, order), ...) quick-bar defaults
    }


_G = "ModernDisplayGuided"
_S = "ModernDisplaySketch"
_C = "ModernDisplayCmd"
_A = "ModernDisplayAssembly"

COMMANDS = (
    # -- guided solid panels (strip "Solid" section) -------------------------
    _c("Modern_Extrude", _G, "ModernExtrudeCommand", "Extrude",
       "PartDesign_Pad", "Solid", 0, menu=(0, 0), panel="extrude",
       panel_cls="GuidedExtrudePanel",
       edit_types=("PartDesign::Pad",),
       shown=(("feature", 1), ("sketch", 1)), quick=(("feature", 0),)),
    _c("Modern_Revolve", _G, "ModernRevolveCommand", "Revolve",
       "PartDesign_Revolution", "Solid", 1, menu=(0, 1), panel="revolve",
       panel_cls="GuidedRevolvePanel",
       edit_types=("PartDesign::Revolution", "PartDesign::Groove"),
       shown=(("feature", 2), ("sketch", 2)), quick=(("feature", 1),)),
    _c("Modern_Pocket", _G, "ModernPocketCommand", "Pocket",
       "PartDesign_Pocket", "Solid", 2, menu=(0, 2), panel="pocket",
       panel_cls="GuidedPocketPanel",
       edit_types=("PartDesign::Pocket",),
       shown=(("feature", 3), ("sketch", 3)), quick=(("feature", 2),)),
    _c("Modern_Hole", _G, "ModernHoleCommand", "Hole",
       "PartDesign_Hole", "Solid", 3, menu=(0, 3), panel="hole",
       panel_cls="GuidedHolePanel",
       edit_types=("PartDesign::Hole",),
       shown=(("feature", 4),), quick=(("feature", 3),)),
    _c("Modern_Fillet", _G, "ModernFilletCommand", "Fillet",
       "PartDesign_Fillet", "Solid", 4, menu=(0, 4), panel="fillet",
       panel_cls="GuidedFilletPanel",
       edit_types=("PartDesign::Fillet",),
       shown=(("feature", 5),), quick=(("feature", 4),)),
    _c("Modern_Chamfer", _G, "ModernChamferCommand", "Chamfer",
       "PartDesign_Chamfer", "Solid", 5, menu=(0, 5), panel="chamfer",
       panel_cls="GuidedChamferPanel",
       edit_types=("PartDesign::Chamfer",),
       shown=(("feature", 6),), quick=(("feature", 5),)),
    _c("Modern_Shell", _G, "ModernShellCommand", "Shell",
       "PartDesign_Thickness", "Solid", 6, menu=(0, 6), panel="shell",
       panel_cls="GuidedShellPanel",
       edit_types=("PartDesign::Thickness",),
       shown=(("feature", 7),), quick=(("feature", 6),)),
    # R-3: Pattern / Mirror / Loft / Sweep join the strip overflow
    # (not the default shown subset -- Neal's shown-subset model).
    # R-11: Pattern / Mirror / Loft / Sweep / Offset plane /
    # Split Body join guided edit (tree + timeline double-click
    # re-open the guided panel on the existing feature).
    _c("Modern_Pattern", _G, "ModernPatternCommand", "Pattern",
       "PartDesign_LinearPattern", "Solid", 7, menu=(0, 7),
       panel="pattern", panel_cls="GuidedPatternPanel",
       edit_types=("PartDesign::LinearPattern",
                   "PartDesign::PolarPattern",
                   "PartDesign::PathPattern")),
    _c("Modern_Mirror", _G, "ModernMirrorCommand", "Mirror",
       "PartDesign_Mirrored", "Solid", 8, menu=(0, 8),
       panel="mirror", panel_cls="GuidedMirrorPanel",
       edit_types=("PartDesign::Mirrored",)),
    _c("Modern_Loft", _G, "ModernLoftCommand", "Loft",
       "PartDesign_AdditiveLoft", "Solid", 9, menu=(0, 9),
       panel="loft", panel_cls="GuidedLoftPanel",
       edit_types=("PartDesign::AdditiveLoft",
                   "PartDesign::SubtractiveLoft")),
    _c("Modern_Sweep", _G, "ModernSweepCommand", "Sweep",
       "PartDesign_AdditivePipe", "Solid", 10, menu=(0, 10),
       panel="sweep", panel_cls="GuidedSweepPanel",
       edit_types=("PartDesign::AdditivePipe",
                   "PartDesign::SubtractivePipe")),
    _c("Modern_OffsetPlane", _G, "ModernOffsetPlaneCommand",
       "Offset plane", "PartDesign_Plane", "Construct", 0,
       menu=(0, 11), panel="offsetplane",
       panel_cls="GuidedOffsetPlanePanel",
       edit_types=("PartDesign::Plane",),
       shown=(("sketch", 4),)),
    _c("Modern_SplitBody", _G, "ModernSplitBodyCommand", "Split Body",
       "PartDesign_Boolean", "Modify", 0, menu=(0, 12),
       panel="splitbody", panel_cls="GuidedSplitBodyPanel",
       reopen=True),
    _c("Modern_Form", "ModernDisplayForm", "FormCommand", "Form",
       section="Form", strip_order=0, menu=(0, 13), toggle="form_tools"),
    # R-3: Versions / Macros join the menu (were strip/palette only).
    _c("Modern_Versions", "ModernDisplayVersions", "VersionsCommand",
       "Versions", section="History", strip_order=0, menu=(0, 14),
       toggle="versions"),
    _c("Modern_Macros", "ModernDisplayMacros", "MacrosCommand",
       "Macros", section="Automation", strip_order=0, menu=(0, 15),
       toggle="macros"),
    # ASM-1: guided assembly entry.  One panel, three commands
    # preselecting its action; all behind the Assembly tools
    # toggle, in the strip overflow until pinned.
    _c("Modern_Assembly", _A, "AssemblyCommand", "Assembly tools",
       "Geoassembly", "Assembly", 0, menu=(0, 16),
       panel="assembly", panel_cls="GuidedAssemblyPanel",
       panel_module=_A, toggle="assembly_tools"),
    _c("Modern_AssemblyInsert", _A, "AssemblyInsertCommand",
       "Insert component", "LinkImport", "Assembly", 1,
       menu=(0, 17), panel="assembly_insert",
       panel_cls="GuidedAssemblyPanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 0),)),
    _c("Modern_AssemblyNewComponent", _A,
       "AssemblyNewComponentCommand", "New component",
       "Geofeaturegroup", "Assembly", 2, menu=(0, 18),
       panel="assembly_new", panel_cls="GuidedAssemblyPanel",
       panel_module=_A, toggle="assembly_tools"),
    # ASM-2: guided joint panel.  Behind both the Assembly
    # tools toggle and its own guided-joint toggle.  ASM-3 adds
    # discoverable Tangent and Coupling ratio entries opening
    # the same panel preselected (stock Tangent is combo-only).
    _c("Modern_AssemblyJoint", _A, "AssemblyJointCommand",
       "Joint", "Assembly_CreateJointRevolute", "Assembly", 3,
       menu=(0, 19), panel="assembly_joint",
       panel_cls="GuidedJointPanel", panel_module=_A,
       toggle=("assembly_tools", "guided_joint_panel"),
       quick=(("assembly", 1),)),
    _c("Modern_AssemblyJointTangent", _A,
       "AssemblyJointTangentCommand", "Tangent joint",
       "Assembly_CreateJointTangent", "Assembly", 4,
       menu=(0, 20), panel="assembly_joint_tangent",
       panel_cls="GuidedJointPanel", panel_module=_A,
       toggle=("assembly_tools", "guided_joint_panel")),
    _c("Modern_AssemblyJointRatio", _A,
       "AssemblyJointRatioCommand", "Coupling ratio",
       "Assembly_CreateJointGears", "Assembly", 5,
       menu=(0, 21), panel="assembly_joint_ratio",
       panel_cls="GuidedJointPanel", panel_module=_A,
       toggle=("assembly_tools", "guided_joint_panel")),
    # ASM-4: guided ground / rigid group / suppression entries.
    # Panel actions with Select rows replacing the selection-first
    # stock commands (silent no-ops with no selection); behind the
    # Assembly tools toggle only (no new D8 switch).
    _c("Modern_AssemblyGround", _A, "AssemblyGroundCommand",
       "Ground component", "Assembly_ToggleGrounded",
       "Assembly", 6, menu=(0, 22), panel="assembly_ground",
       panel_cls="GuidedGroundPanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 2),)),
    _c("Modern_AssemblyRigidGroup", _A,
       "AssemblyRigidGroupCommand", "Rigid group",
       "Assembly_CreateJointRigidGroup", "Assembly", 7,
       menu=(0, 23), panel="assembly_rigid",
       panel_cls="GuidedRigidGroupPanel", panel_module=_A,
       toggle="assembly_tools"),
    _c("Modern_AssemblySuppress", _A, "AssemblySuppressCommand",
       "Suppress joints", "feature_suppressed", "Assembly", 8,
       menu=(0, 24), panel="assembly_suppress",
       panel_cls="GuidedAssemblyPanel", panel_module=_A,
       toggle="assembly_tools"),
    # ASM-5: drive joints by number.  Same guided joint panel
    # with the drive section enabled; behind both toggles,
    # no new D8 switch.
    _c("Modern_AssemblyDrive", _A, "AssemblyDriveCommand",
       "Drive joint by number",
       "Assembly_CreateJointRevolute", "Assembly", 9,
       menu=(0, 25), panel="assembly_joint_drive",
       panel_cls="GuidedJointPanel", panel_module=_A,
       toggle=("assembly_tools", "guided_joint_panel")),
    # ASM-6: plain-words diagnostics + interference.  One
    # guided panel, two entries preselecting its section;
    # behind the Assembly tools toggle only.
    _c("Modern_AssemblyDiagnostics", _A,
       "AssemblyDiagnosticsCommand", "Assembly diagnostics",
       "Assembly_SolveAssembly", "Assembly", 10,
       menu=(0, 26), panel="assembly_diagnostics",
       panel_cls="GuidedDiagnosticsPanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 3),)),
    _c("Modern_AssemblyInterference", _A,
       "AssemblyInterferenceCommand", "Check interference",
       "Assembly_SelectJointsOfComponent", "Assembly", 11,
       menu=(0, 27), panel="assembly_interference",
       panel_cls="GuidedDiagnosticsPanel", panel_module=_A,
       toggle="assembly_tools"),
    # ASM-7: guided component pattern + mirror.  Behind the
    # Assembly tools toggle only (the plan's strip toggle).
    _c("Modern_AssemblyPattern", _A,
       "AssemblyPatternCommand", "Pattern component",
       "PartDesign_LinearPattern", "Assembly", 12,
       menu=(0, 28), panel="assembly_pattern",
       panel_cls="GuidedPatternPanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 4),)),
    _c("Modern_AssemblyMirror", _A,
       "AssemblyMirrorCommand", "Mirror component",
       "PartDesign_Mirrored", "Assembly", 13,
       menu=(0, 29), panel="assembly_mirror",
       panel_cls="GuidedMirrorPanel", panel_module=_A,
       toggle="assembly_tools"),
    # ASM-8: guided exploded view + named snapshots.  Behind
    # the Assembly tools toggle only (no new switch).
    _c("Modern_AssemblyExploded", _A,
       "AssemblyExplodedCommand", "Exploded view",
       "Assembly_ExplodedView", "Assembly", 14,
       menu=(0, 30), panel="assembly_exploded",
       panel_cls="GuidedExplodedPanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 5),)),
    _c("Modern_AssemblySnapshot", _A,
       "AssemblySnapshotCommand", "Snapshot",
       "Std_ViewScreenShot", "Assembly", 15,
       menu=(0, 31), panel="assembly_snapshot",
       panel_cls="GuidedSnapshotPanel", panel_module=_A,
       toggle="assembly_tools"),
    # ASM-9: guided bill of materials (in-panel preview table,
    # column chooser; pattern elements counted, suppressed
    # excluded) + component isolate (Show all in the same panel
    # is the way back).  Behind the Assembly tools toggle only.
    _c("Modern_AssemblyBom", _A,
       "AssemblyBomCommand", "Bill of materials",
       "Assembly_BillOfMaterials", "Assembly", 16,
       menu=(0, 32), panel="assembly_bom",
       panel_cls="GuidedBomPanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 6),)),
    _c("Modern_AssemblyIsolate", _A,
       "AssemblyIsolateCommand", "Isolate component",
       "Std_ToggleVisibility", "Assembly", 17,
       menu=(0, 33), panel="assembly_isolate",
       panel_cls="GuidedIsolatePanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 7),)),
    # ASM-10: guided simulation (motions list, joint + formula
    # fields, generate, player, export; sim-honesty limits
    # stated in the panel).  Behind the Assembly tools toggle
    # only (no new switch); the entry is gated on a motion
    # joint, like the stock simulation entry.
    _c("Modern_AssemblySimulation", _A,
       "AssemblySimulationCommand", "Simulation",
       "Assembly_CreateSimulation", "Assembly", 18,
       menu=(0, 34), panel="assembly_simulation",
       panel_cls="GuidedSimulationPanel", panel_module=_A,
       toggle="assembly_tools", quick=(("assembly", 8),)),
    # Contact sets (owner's pick 2026-12-19): guided set
    # panel + the stored Enable toggle.  Behind the
    # Assembly tools toggle and the D8 Contact sets switch
    # (default ON); enforcement itself is opt-in per
    # assembly (stored flag, default OFF).
    _c("Modern_AssemblyContactSets", _A,
       "AssemblyContactSetsCommand",
       "Define contact sets",
       "Assembly_CreateJointRigidGroup", "Assembly", 19,
       menu=(0, 35), panel="assembly_contact",
       panel_cls="GuidedContactSetsPanel", panel_module=_A,
       toggle=("assembly_tools",
               "modern_chrome_contact_sets")),
    _c("Modern_AssemblyEnableContactSets", _A,
       "AssemblyEnableContactSetsCommand",
       "Enable contact sets",
       "Assembly_CreateJointRigidGroup", "Assembly", 20,
       menu=(0, 36),
       toggle=("assembly_tools",
               "modern_chrome_contact_sets")),
    # Configurations (owner's pick 2026-12-19): named
    # variants of a design -- a table whose columns are
    # configurations and whose rows are the document's
    # parameters plus solid-feature suppression.  Behind
    # the D8 Configurations switch (default ON within
    # chrome); off restores the honest-disabled Configure
    # tools exactly.  Strip labels stay distinct from the
    # "Configurations" toggle label.
    _c("Modern_ConfigureComponent", "ModernDisplayConfigurations",
       "ConfigureComponentCommand", "Configure component",
       "PartDesign_Body", "Solid", 11, menu=(0, 37),
       panel="configure_component",
       panel_cls="GuidedConfigurationsPanel",
       panel_module="ModernDisplayConfigurations",
       toggle="modern_chrome_configurations"),
    _c("Modern_ConfigurationTable",
       "ModernDisplayConfigurations",
       "ConfigurationTableCommand", "Configuration table",
       "PartDesign_Body", "Solid", 12, menu=(0, 38),
       panel="configuration_table",
       panel_cls="GuidedConfigurationsPanel",
       panel_module="ModernDisplayConfigurations",
       toggle="modern_chrome_configurations"),

    # -- sketch ---------------------------------------------------------------
    # R-3: the strip Sketch button runs this guided flow (the same
    # one the menu and quick bar run), not the stock attachment
    # dialog (H-S5: two new-sketch flows).
    _c("Modern_CreateSketch", _S, "ModernCreateSketchCommand",
       "New sketch", "Sketcher_NewSketch", "Sketch", 0, menu=(1, 0),
       shown=(("feature", 0), ("sketch", 0)), quick=(("feature", 7),)),
    _c("Modern_Dimension", _S, "ModernDimensionCommand", "Dimension",
       "Constraint_Distance", menu=(1, 1), quick=(("sketch", 4),)),
    _c("Modern_ToggleDimensionDriving", _S,
       "ModernToggleDimensionDrivingCommand", "Toggle Dimension Driving",
       "Sketcher_ToggleConstraint", menu=(1, 2)),
    _c("Modern_Line", _S, "ModernLineCommand", "Line",
       "Sketcher_CreateLine", menu=(1, 3), quick=(("sketch", 0),)),
    _c("Modern_Rectangle", _S, "ModernRectangleCommand", "Rectangle",
       "Sketcher_CreateRectangle", menu=(1, 4), quick=(("sketch", 1),)),
    _c("Modern_Point", _S, "ModernPointCommand", "Point",
       "Sketcher_CreatePoint", menu=(1, 5)),
    _c("Modern_MidpointLine", _S, "ModernMidpointLineCommand",
       "Midpoint Line", "Sketcher_CreateLine", menu=(1, 6)),
    _c("Modern_Circle", _S, "ModernCircleCommand", "Circle",
       "Sketcher_CreateCircle", menu=(1, 7), quick=(("sketch", 2),)),
    _c("Modern_Arc", _S, "ModernArcCommand", "Arc",
       "Sketcher_CreateArc", menu=(1, 8), quick=(("sketch", 3),)),
    _c("Modern_Ellipse", _S, "ModernEllipseCommand", "Ellipse",
       "Sketcher_CreateEllipseByCenter", menu=(1, 9)),
    _c("Modern_Slot", _S, "ModernSlotCommand", "Slot",
       "Sketcher_CreateSlot", menu=(1, 10)),
    _c("Modern_Polygon", _S, "ModernPolygonCommand", "Polygon",
       "Sketcher_CreateRegularPolygon", menu=(1, 11)),
    _c("Modern_Text", _S, "ModernTextCommand", "Text",
       "Sketcher_CreateText", menu=(1, 12)),
    _c("Modern_Spline", _S, "ModernSplineCommand", "Spline",
       "Sketcher_CreateBSpline", menu=(1, 13)),
    _c("Modern_Trim", _S, "ModernTrimCommand", "Trim",
       "Sketcher_Trimming", menu=(1, 14), quick=(("sketch", 5),)),
    _c("Modern_Extend", _S, "ModernExtendCommand", "Extend",
       "Sketcher_Extend", menu=(1, 15)),
    _c("Modern_Break", _S, "ModernBreakCommand", "Break",
       "Sketcher_Split", menu=(1, 16)),
    _c("Modern_Offset", _S, "ModernOffsetCommand", "Offset",
       "Sketcher_Offset", menu=(1, 17), quick=(("sketch", 6),)),
    # Sketch Fillet/Chamfer/Mirror/Pattern register under the
    # Modern_Sketch* prefix -- the guided solid tools own the bare
    # names (S11/S12 precedent).
    _c("Modern_SketchFillet", _S, "ModernFilletCommand", "Sketch Fillet",
       "Sketcher_CreateFillet", menu=(1, 18)),
    _c("Modern_SketchChamfer", _S, "ModernChamferCommand",
       "Sketch Chamfer", "Sketcher_CreateChamfer", menu=(1, 19)),
    _c("Modern_SketchMirror", _S, "ModernSketchMirrorCommand",
       "Sketch Mirror", "Sketcher_MirrorSketch", menu=(1, 20),
       quick=(("sketch", 7),)),
    _c("Modern_SketchRectPattern", _S, "ModernSketchRectPatternCommand",
       "Sketch Rectangular Pattern", "Sketcher_RectangularArray",
       menu=(1, 21)),
    _c("Modern_SketchCircPattern", _S, "ModernSketchCircPatternCommand",
       "Sketch Circular Pattern", "Sketcher_PolarArray", menu=(1, 22)),
    _c("Modern_SketchMove", _S, "ModernSketchMoveCommand", "Sketch Move",
       "Sketcher_Move", menu=(1, 23)),
    _c("Modern_SketchScale", _S, "ModernSketchScaleCommand",
       "Sketch Scale", "Sketcher_Scale", menu=(1, 24)),
    _c("Modern_SketchCopy", _S, "ModernSketchCopyCommand", "Sketch Copy",
       "Sketcher_Copy", menu=(1, 25)),
    _c("Modern_SketchProject", _S, "ModernSketchProjectCommand",
       "Sketch Project", "Sketcher_Projection", menu=(1, 26)),
    _c("Modern_SketchCentreline", _S, "ModernCentrelineCommand",
       "Sketch Centreline", "Sketcher_CreateLine_Constr", menu=(1, 27)),
    # R-3: Clean-up joins the menu (was palette/strip only).
    _c("Modern_SketchCleanup", _S, "SketchCleanupCommand",
       "Clean up sketch", menu=(1, 28), toggle="sketch_health"),

    # -- preferences / setup --------------------------------------------------
    _c("ModernDisplay_ApplyPack", _C, "ApplyPackCommand",
       "Apply Modern Display preferences", menu=(2, 0)),
    _c("ModernDisplay_ApplyAlternativeNav", _C,
       "ApplyAlternativeNavCommand",
       "Switch to alternative navigation (middle-mouse pan)",
       menu=(2, 1)),
    _c("ModernDisplay_RevertToStock", _C, "RevertToStockCommand",
       "Revert to original defaults", menu=(2, 2)),
    _c("ModernDisplay_ApplyRibbonLayout", _C, "ApplyRibbonLayoutCommand",
       "Apply Modern Ribbon Layout", menu=(3, 0)),
    _c("ModernDisplay_RevertRibbonLayout", _C,
       "RevertRibbonLayoutCommand", "Revert Modern Ribbon Layout",
       menu=(3, 1)),
    _c("ModernDisplay_ApplyPieMenuPresets", _C,
       "ApplyPieMenuPresetsCommand", "Apply PieMenu Modern presets",
       menu=(4, 0)),
    _c("ModernDisplay_RevertPieMenuPresets", _C,
       "RevertPieMenuPresetsCommand", "Revert PieMenu Modern presets",
       menu=(4, 1)),
    _c("ModernDisplay_ApplySearchBarDefaults", _C,
       "ApplySearchBarDefaultsCommand", "Apply SearchBar Modern defaults",
       menu=(4, 2)),
    _c("ModernDisplay_RevertSearchBarDefaults", _C,
       "RevertSearchBarDefaultsCommand",
       "Revert SearchBar Modern defaults", menu=(4, 3)),
    _c("ModernDisplay_WarmSearchBarCache", _C, "WarmSearchBarCacheCommand",
       "Warm SearchBar cache (activate all workbenches once)",
       menu=(4, 4)),
    _c("ModernDisplay_CommandPalette", _C, "CommandPaletteCommand",
       "Command palette", menu=(5, 0)),
    # R-13: the one Settings home and the key map are menu
    # commands too, so they are findable even with the strip
    # hidden; both open the same surfaces the strip opens.
    _c("ModernDisplay_Settings", _C, "SettingsCommand",
       "Modern Display settings", menu=(5, 1)),
    _c("ModernDisplay_KeyMap", _C, "KeyMapCommand",
       "Key map and setup summary", menu=(5, 2)),
    # R-13: no menu entry -- the Settings home owns this switch
    # now (the command stays registered for the palette).
    _c("ModernDisplay_ToggleSelectionSwitching", _C,
       "ToggleSelectionSwitchingCommand",
       "Selection-driven ribbon switching",
       toggle="selection_switching"),
    _c("ModernDisplay_ShowTaskStrip", _C, "ShowTaskStripCommand",
       "Show task strip", menu=(7, 0)),
    _c("ModernDisplay_HideTaskStrip", _C, "HideTaskStripCommand",
       "Hide task strip", menu=(7, 1)),
    _c("ModernDisplay_ShowTimelineStrip", _C, "ShowTimelineStripCommand",
       "Show timeline strip", menu=(7, 2)),
    _c("ModernDisplay_HideTimelineStrip", _C, "HideTimelineStripCommand",
       "Hide timeline strip", menu=(7, 3)),
    _c("ModernDisplay_ToggleComboView", _C, "ToggleComboViewCommand",
       "Toggle Model panel (ComboView)", menu=(7, 4)),
)

_BY_NAME = dict((entry["name"], entry) for entry in COMMANDS)

# Stock commands the strip / buttons also run (not registered by
# this workbench; the icon fallback still names them).
STOCK_ICONS = {
    "Sketcher_NewSketch": "Sketcher_NewSketch",
    "Std_ClarifySelection": "tree-pre-sel",
}

# Persisted shown lists from before R-3 name the stock sketch
# command; it now maps to the guided flow (H-S5).
SHOWN_ALIASES = {"Sketcher_NewSketch": "Modern_CreateSketch"}

# Strip section order (overflow grouping + button creation order).
STRIP_SECTIONS = ("Solid", "Sketch", "Construct", "Modify",
                  "Assembly", "Form", "History", "Automation")

MODES = ("feature", "sketch")

# ASM-9: the S-key quick bar gains an assembly set, shown while an
# assembly is in edit.  The strip keeps its feature/sketch modes;
# only the quick bar (defaults + Add... picker) knows "assembly".
QUICKBAR_MODES = MODES + ("assembly",)

# ---------------------------------------------------------------------------
# Toggles (D8 off-switches)
# ---------------------------------------------------------------------------

# R-13: Settings-home group order.  Every toggle names its
# group here; the Settings popup renders groups in this order
# and never restates the list.
SETTINGS_GROUPS = ("Automatic behaviour", "Keys", "Tools",
                   "Assembly", "Teaching")


def _t(tid, label, object_name, tooltip, param, getter, setter,
       strip_setting=True, controls=None, default=True,
       group="Tools"):
    return {
        "id": tid,
        "label": label,
        "object_name": object_name,
        "tooltip": tooltip,
        "param": param,            # Mod/ModernDisplay parameter name
        # ASM-6: one stated default-off switch (interference on
        # solve, cost); every other toggle defaults on.
        "default": bool(default),
        "getter": getter,          # (module, function) names
        "setter": setter,
        "strip_setting": strip_setting,
        "group": group,
        # Commands hidden while off (tuple; a bare name is
        # normalised to a one-tuple).
        "controls": ((controls,) if isinstance(controls, str)
                     else tuple(controls or ())),
    }


TOGGLES = (
    _t("instant3d", "Instant3D", "ModernStrip_Instant3D",
       "Drag-face editing: dragging a committed feature's "
       "face resizes it live (1 mm snap); dragging past zero "
       "flips it between extrude and cut. Off restores "
       "panel-only editing.",
       "Instant3D",
       ("ModernDisplayCmd", "instant3d_enabled"),
       ("ModernDisplayCmd", "set_instant3d"), strip_setting=True, group="Automatic behaviour"),
    _t("delete_guard", "Delete guard", "ModernStrip_DeleteGuard",
       "Delete protection: deleting a Body that other "
       "features depend on warns first (Remove / Delete "
       "Anyway / Cancel). Off restores the silent delete.",
       "DeleteGuard",
       ("ModernDisplayCmd", "delete_guard_enabled"),
       ("ModernDisplayCmd", "set_delete_guard"), strip_setting=True, group="Automatic behaviour"),
    _t("tree_double_click", "Double-click edit",
       "ModernStrip_TreeDoubleClick",
       "Tree double-click: double-clicking a feature in the "
       "tree opens its guided edit panel. Off restores the "
       "plain dialog.",
       "TreeDoubleClickGuidedEdit",
       ("ModernDisplayCmd", "tree_double_click_guided_edit_enabled"),
       ("ModernDisplayCmd", "set_tree_double_click_guided_edit"),
       strip_setting=True, group="Automatic behaviour"),
    _t("versions", "Show Versions", "ModernStrip_VersionsPanel",
       "Versions panel: local version history of the open "
       "document. Off hides the Versions tool and closes "
       "the panel.",
       "VersionsPanel",
       ("ModernDisplayCmd", "versions_enabled"),
       ("ModernDisplayCmd", "set_versions_panel"),
       strip_setting=True, controls="Modern_Versions", group="Tools"),
    _t("macros", "Show Macros", "ModernStrip_MacrosPanel",
       "Macros panel: record guided-panel steps as a named "
       "macro and replay them. Off hides the Macros tool "
       "and closes the panel (and stops any recording).",
       "MacrosPanel",
       ("ModernDisplayCmd", "macros_enabled"),
       ("ModernDisplayCmd", "set_macros_panel"),
       strip_setting=True, controls="Modern_Macros", group="Tools"),
    _t("quick_bar", "S-key quick bar", "ModernStrip_QuickBar",
       "S-key quick bar: press S for a small bar of your "
       "commands at the cursor (Add… pins or unpins tools "
       "for each view; a different set shows while "
       "sketching, and the assembly set while an assembly "
       "is in edit). Off restores S exactly as before; "
       "the D confirmation check has its own switch.",
       "QuickBar",
       ("ModernDisplayCmd", "quick_bar_enabled"),
       ("ModernDisplayCmd", "set_quick_bar"), strip_setting=True, group="Keys"),
    _t("form_tools", "Form tools", "ModernStrip_FormTools",
       "Form tools: sculpt a smooth form (primitive cage, "
       "subdivide, push/pull, convert to a solid). Off "
       "hides the Form tool and panel; the Forms workbench "
       "stays in the workbench menu.",
       "FormTools",
       ("ModernDisplayCmd", "form_tools_enabled"),
       ("ModernDisplayCmd", "set_form_tools"),
       strip_setting=True, controls="Modern_Form", group="Tools"),
    _t("assembly_tools", "Show Assembly tools",
       "ModernStrip_AssemblyTools",
       "Assembly tools: guided assembly entry, insert, "
       "new-component and joint panels in the strip. Off hides the "
       "Assembly section and task and restores the earlier "
       "modern mode; the standard Assembly tools are "
       "untouched.",
       "AssemblyTools",
       ("ModernDisplayCmd", "assembly_tools_enabled"),
       ("ModernDisplayCmd", "set_assembly_tools"),
       strip_setting=True,
       controls=("Modern_Assembly", "Modern_AssemblyInsert",
                 "Modern_AssemblyNewComponent",
                 "Modern_AssemblyJoint",
                 "Modern_AssemblyJointTangent",
                 "Modern_AssemblyJointRatio",
                 "Modern_AssemblyGround",
                 "Modern_AssemblyRigidGroup",
                 "Modern_AssemblySuppress",
                 "Modern_AssemblyDrive",
                 "Modern_AssemblyDiagnostics",
                 "Modern_AssemblyInterference",
                 "Modern_AssemblyPattern",
                 "Modern_AssemblyMirror",
                 "Modern_AssemblyExploded",
                 "Modern_AssemblySnapshot",
                 "Modern_AssemblyBom",
                 "Modern_AssemblyIsolate",
                 "Modern_AssemblySimulation"), group="Assembly"),
    _t("guided_joint_panel", "Guided joint panel",
       "ModernStrip_GuidedJointPanel",
       "Guided joint panel: the guided Joint entry in the "
       "Assembly section. Off hides only that entry and "
       "closes its panel; the standard Assembly tools and "
       "its joint commands are untouched.",
       "GuidedJointPanel",
       ("ModernDisplayCmd", "guided_joint_panel_enabled"),
       ("ModernDisplayCmd", "set_guided_joint_panel"),
       strip_setting=True,
       controls=("Modern_AssemblyJoint",
                 "Modern_AssemblyJointTangent",
                 "Modern_AssemblyJointRatio",
                 "Modern_AssemblyDrive"), group="Assembly"),
    _t("assembly_status_banner", "Assembly status banner",
       "ModernStrip_AssemblyStatusBanner",
       "Assembly status banner: the plain-words solve status "
       "at the top of the Assembly diagnostics panel. Off "
       "hides only that banner; the diagnostics list and the "
       "interference check stay usable.",
       "AssemblyStatusBanner",
       ("ModernDisplayCmd", "assembly_status_banner_enabled"),
       ("ModernDisplayCmd", "set_assembly_status_banner"),
       strip_setting=True, group="Assembly"),
    _t("assembly_interference_on_solve",
       "Check interference on solve",
       "ModernStrip_AssemblyInterferenceOnSolve",
       "Check interference on solve: also run the overlap "
       "check after every solve and list the pairs in the "
       "diagnostics panel. Default off -- the boolean check "
       "is expensive on large assemblies; the panel's Run "
       "check button works either way.",
       "AssemblyCheckInterferenceOnSolve",
       ("ModernDisplayCmd",
        "assembly_interference_on_solve_enabled"),
       ("ModernDisplayCmd",
        "set_assembly_interference_on_solve"),
       strip_setting=True, default=False, group="Assembly"),
    _t("selection_switching", "Selection-driven ribbon switching",
       "ModernStrip_SelectionSwitching",
       "Selection-driven switching: selecting an object "
       "activates the workbench owning its tools. Off leaves "
       "the active workbench alone.",
       "SelectionSwitching",
       ("ModernDisplayCmd", "selection_switching_enabled"),
       ("ModernDisplayCmd", "set_selection_switching"), group="Automatic behaviour"),
    _t("sketch_health", "Sketch health", "ModernStrip_SketchHealth",
       "Sketch health: the one-click cleanup of extra "
       "constraints in the sketch palette. Off hides it.",
       "SketchHealthEnabled",
       ("ModernDisplaySketch", "sketch_health_enabled"),
       ("ModernDisplaySketch", "set_sketch_health_enabled"),
       controls="Modern_SketchCleanup", group="Tools"),
    # R-13: the switches that had no home in Settings (or no
    # switch at all) join the one Settings home.  Each defaults
    # ON; off restores the earlier behaviour exactly.
    _t("status_readout", "Selection readout",
       "ModernStrip_StatusReadout",
       "Selection readout: the status bar names what is "
       "selected (and a picked face's area). Off leaves the "
       "status bar exactly as it was before.",
       "StatusReadout",
       ("ModernDisplayCmd", "status_readout_enabled"),
       ("ModernDisplayCmd", "set_status_readout"),
       group="Automatic behaviour"),
    _t("confirm_key", "D-key confirm check",
       "ModernStrip_ConfirmKey",
       "D-key confirm check: while a panel is open or a "
       "sketch is in edit, press D to raise the \u2713 check "
       "at the cursor, then click \u2713 to confirm. Off "
       "restores D exactly as before; the S quick bar has "
       "its own switch.",
       "ConfirmKey",
       ("ModernDisplayCmd", "confirm_key_enabled"),
       ("ModernDisplayCmd", "set_confirm_key"),
       group="Keys"),
    # R-14: guided inference is listed in the panel (Assumptions
    # section) with per-entry Undo / No+ decline.  Off = silent
    # inference exactly as before; the sketch log is separate.
    _t("assumption_log", "Assumption log in guided panels",
       "ModernStrip_AssumptionLog",
       "Assumption log: choices a guided panel makes for you "
       "(automatic operation, tangent-chain expansion, "
       "linked-sketch offers, whole-sketch profile) are listed "
       "in the panel, each with Undo and No+ (not again in this "
       "panel). Off makes those choices silently, exactly as "
       "before; the sketch assumption log is separate.",
       "AssumptionLog",
       ("ModernDisplayPanelBase", "assumption_log_enabled"),
       ("ModernDisplayPanelBase", "set_assumption_log"),
       group="Automatic behaviour"),
    # R-17: the per-face shell thickness table is checked
    # before it builds (duplicate face, table pointing at
    # another feature, more than one solid) and refuses in
    # plain words.  Off restores the earlier handling exactly.
    _t("shell_table_validation", "Shell thickness table check",
       "ModernStrip_ShellTableValidation",
       "Shell thickness table check: a Shell whose per-face "
       "thickness table lists a face twice, points at a "
       "different feature, or sits on more than one solid "
       "refuses in plain words instead of building something "
       "else. Off restores the earlier table handling exactly.",
       "ShellTableValidation",
       ("ModernDisplayCmd", "shell_table_validation_enabled"),
       ("ModernDisplayCmd", "set_shell_table_validation"),
       group="Tools"),
    # UI-1: modern chrome layout.  Default OFF -- the one
    # switch that starts off, because it replaces the whole
    # window chrome; off is exactly the earlier window.
    _t("modern_chrome", "Modern chrome layout",
       "ModernStrip_ModernChrome",
       "Modern chrome layout: ribbon tabs across the top, "
       "browser tree on the left, timeline along the bottom, "
       "and the standard menus, toolbars and panels hidden. "
       "Off restores the earlier window exactly.",
       "ModernChrome",
       ("ModernDisplayChrome", "chrome_enabled"),
       ("ModernDisplayChrome", "set_chrome_enabled"),
       strip_setting=True, default=False, group="Tools"),
    # UI-2: ribbon sizing.  Default ON (every refinement
    # starts on; only the chrome takeover itself starts
    # off).  Off restores the UI-1 ribbon exactly.
    _t("modern_chrome_sizing", "Ribbon tool sizing",
       "ModernStrip_RibbonSizing",
       "Ribbon tool sizing: the first tool in each panel is "
       "large, the rest are compact, the panel name opens "
       "the full tool list, and panels collapse to fit the "
       "window instead of scrolling sideways. Off restores "
       "the earlier ribbon exactly.",
       "ModernChromeSizing",
       ("ModernDisplayChrome", "ribbon_sizing_enabled"),
       ("ModernDisplayChrome", "set_ribbon_sizing_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-3: application bar.  Default ON; off restores the
    # UI-2 ribbon exactly (Settings and the view-cube
    # placeholder back in the tab row).
    _t("modern_chrome_appbar", "Application bar",
       "ModernStrip_AppBar",
       "Application bar: file menu, save, undo and redo, "
       "open-document tabs and the workspace label in a "
       "strip above the ribbon tabs. Off restores the "
       "earlier ribbon exactly, with Settings back in the "
       "tab row.",
       "ModernChromeAppBar",
       ("ModernDisplayChrome", "appbar_enabled"),
       ("ModernDisplayChrome", "set_appbar_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-4: browser completeness.  Default ON; off restores
    # the UI-3 browser exactly (one column, no eyes, no
    # settings or named-view nodes, no context menu).
    _t("modern_chrome_browser", "Browser tools",
       "ModernStrip_BrowserTools",
       "Browser tools: eye buttons to show and hide things, "
       "document settings and named views, a right-click "
       "menu with isolate, rename and delete, the active "
       "body highlighted, and drag to reorder features. "
       "Off restores the earlier browser exactly.",
       "ModernChromeBrowser",
       ("ModernDisplayChrome", "browser_tools_enabled"),
       ("ModernDisplayChrome", "set_browser_tools_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-5: view cube and navigation bar.  Default ON; off
    # restores the UI-4 window exactly (placeholder label
    # back, canvas cube restored).
    _t("modern_chrome_viewcube",
       "View cube and navigation bar",
       "ModernStrip_ViewCubeNav",
       "View cube and navigation bar: a cube at the top "
       "right of the view (click a face, edge or corner to "
       "snap to that view, drag to orbit) and a bar at the "
       "bottom centre for orbit, fit, pan, zoom, display "
       "settings and views. Off restores the earlier window "
       "exactly.",
       "ModernChromeViewCube",
       ("ModernDisplayChrome", "viewcube_enabled"),
       ("ModernDisplayChrome", "set_viewcube_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-6: contextual Sketch tab.  Default ON; off restores
    # the UI-5 window exactly (no Sketch tab in sketch edit,
    # view cube stays a cube, sketch palette is the home).
    _t("modern_chrome_sketch_tab", "Sketch tab",
       "ModernStrip_SketchTab",
       "Sketch tab: while a sketch is being edited, the "
       "ribbon swaps to sketch tools (create, modify, "
       "constraints, dimensions and a prominent Finish "
       "Sketch) and the view cube flattens to the plane "
       "you are sketching on. Off restores the earlier "
       "window exactly, with the sketch palette as the "
       "sketch home.",
       "ModernChromeSketchTab",
       ("ModernDisplayChrome", "sketch_tab_enabled"),
       ("ModernDisplayChrome", "set_sketch_tab_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-7: marking menu.  Default ON; off restores the
    # UI-6 canvas right-click behaviour exactly.
    _t("modern_chrome_marking_menu", "Marking menu",
       "ModernStrip_MarkingMenu",
       "Marking menu: right-click on the model opens a "
       "round menu at the cursor (repeat, press pull, hole, "
       "sketch, move or copy, undo, redo, delete) with more "
       "choices below it, matched to what you right-clicked. "
       "Off restores the earlier right-click menu exactly.",
       "ModernChromeMarkingMenu",
       ("ModernDisplayChrome", "marking_menu_enabled"),
       ("ModernDisplayChrome", "set_marking_menu_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-8: dialog placement and panel chrome.  Default ON;
    # off restores the UI-7 panel placement exactly.
    _t("modern_chrome_panel_placement", "Panel placement",
       "ModernStrip_PanelPlacement",
       "Panel placement: guided panels sit at the right edge "
       "of the view below the ribbon, titled with the tool "
       "name, with OK and Cancel at the bottom right and a "
       "chevron to collapse the panel. Off restores the "
       "earlier panel placement exactly.",
       "ModernChromePanelPlacement",
       ("ModernDisplayChrome", "panel_placement_enabled"),
       ("ModernDisplayChrome", "set_panel_placement_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-9: drawn-by-us tool icons.  Default ON; off
    # restores the UI-8 icons exactly.
    _t("modern_chrome_icons", "Tool icons",
       "ModernStrip_ToolIcons",
       "Tool icons: drawn pictures for every ribbon tool, "
       "the application bar and the right-click menu, "
       "including tools that are not available yet. Off "
       "restores the earlier icons exactly.",
       "ModernChromeIcons",
       ("ModernDisplayChrome", "icons_enabled"),
       ("ModernDisplayChrome", "set_icons_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-10: remaining tabs' tools.  Default ON; off
    # restores the UI-9 tabs exactly.
    _t("modern_chrome_remaining_tabs",
       "Remaining tabs' tools",
       "ModernStrip_RemainingTabs",
       "Remaining tabs' tools: the Surface, Mesh, Sheet "
       "Metal, Plastic, Manage, Utilities and Automation "
       "tabs carry their full tool lists, mapped to real "
       "commands where they exist and disabled with a "
       "plain-words reason where they do not. Off "
       "restores the earlier tabs exactly.",
       "ModernChromeRemainingTabs",
       ("ModernDisplayChrome", "remaining_tabs_enabled"),
       ("ModernDisplayChrome",
        "set_remaining_tabs_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-11: assembly environment chrome.  Default ON; off
    # restores the UI-10 window exactly (earlier Assemble
    # panel, browser component list and body timeline).
    _t("modern_chrome_assembly", "Assembly chrome",
       "ModernStrip_AssemblyChrome",
       "Assembly chrome: the Assemble panel carries every "
       "assembly tool, the browser shows components as a "
       "linked tree with a Relationships folder for joints, "
       "the active component is highlighted, joint origins "
       "show and hide from the browser, and the timeline "
       "groups components and relationships while an "
       "assembly is active. Off restores the earlier "
       "assembly layout exactly.",
       "ModernChromeAssembly",
       ("ModernDisplayChrome", "assembly_chrome_enabled"),
       ("ModernDisplayChrome",
        "set_assembly_chrome_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # UI-12: timeline chrome parity.  Default ON; off
    # restores the UI-11 timeline exactly (text steps,
    # scrub slider, earlier right-click menu).
    _t("modern_chrome_timeline", "Timeline chrome",
       "ModernStrip_TimelineChrome",
       "Timeline chrome: a drawn picture for every "
       "feature, each sketch grouped with the feature "
       "that uses it, a draggable end-of-design flag, "
       "step and play buttons, and a fuller right-click "
       "menu on each step. Off restores the earlier "
       "timeline exactly.",
       "ModernChromeTimeline",
       ("ModernDisplayChrome", "timeline_chrome_enabled"),
       ("ModernDisplayChrome",
        "set_timeline_chrome_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # Contact sets: default ON within chrome (chrome
    # itself stays default OFF); off restores the earlier
    # Assemble panel exactly (Contact Sets and Enable
    # Contact Sets disabled with their plain-words reason)
    # and stops all enforcement.  The per-assembly Enable
    # flag stored in the document is separate and defaults
    # OFF, so enforcement is opt-in per assembly.
    _t("modern_chrome_contact_sets", "Contact sets",
       "ModernStrip_ContactSets",
       "Contact sets: group components into sets that "
       "stop against each other when driven or dragged "
       "in the joint panel, instead of passing through. "
       "Enforcement is switched on per assembly with "
       "Enable Contact Sets and is off until then. Off "
       "restores the earlier Assemble panel exactly and "
       "stops all enforcement.",
       "ModernChromeContactSets",
       ("ModernDisplayChrome", "contact_sets_enabled"),
       ("ModernDisplayChrome",
        "set_contact_sets_enabled"),
       strip_setting=True, default=True, group="Tools"),
    # Configurations: default ON within chrome (chrome
    # itself stays default OFF); off restores the earlier
    # Configure panel exactly (Configure Component and
    # Configuration Table disabled with their plain-words
    # reason), the commands go inactive, the browser
    # marker disappears, and stored tables are untouched.
    _t("modern_chrome_configurations", "Configurations",
       "ModernStrip_Configurations",
       "Configurations: named variants of a design in "
       "one table -- columns are configurations, rows "
       "are parameters and included or suppressed "
       "features; switching applies that variant and "
       "reports what changed. Off restores the earlier "
       "Configure panel exactly and leaves stored "
       "tables untouched.",
       "ModernChromeConfigurations",
       ("ModernDisplayChrome", "configurations_enabled"),
       ("ModernDisplayChrome",
        "set_configurations_enabled"),
       strip_setting=True, default=True, group="Tools"),
    _t("first_run_teaching", "First-run welcome",
       "ModernStrip_FirstRunTeaching",
       "First-run welcome: a one-time banner in the strip "
       "teaching the S, D and Ctrl+K keys and where the "
       "settings live. Off never shows it; the key map "
       "stays in Settings and the menu either way.",
       "FirstRunTeaching",
       ("ModernDisplayFirstRun", "teaching_enabled"),
       ("ModernDisplayFirstRun", "set_teaching"),
       group="Teaching"),
)

_TOGGLE_BY_ID = dict((t["id"], t) for t in TOGGLES)

PARAM_GROUP = "User parameter:BaseApp/Preferences/Mod/ModernDisplay"

# ---------------------------------------------------------------------------
# Derivations (pure)
# ---------------------------------------------------------------------------

def command(name):
    """Registry entry for ``name``, or None."""
    return _BY_NAME.get(name)


def command_names():
    return tuple(entry["name"] for entry in COMMANDS)


def registrations():
    """(command, module, class) for every command InitGui registers."""
    return tuple((e["name"], e["module"], e["cls"]) for e in COMMANDS)


def menu_commands():
    """The workbench menu list, separators between groups."""
    entries = [e for e in COMMANDS if e["menu"] is not None]
    entries.sort(key=lambda e: e["menu"])
    out = []
    group = None
    for entry in entries:
        if group is not None and entry["menu"][0] != group:
            out.append("Separator")
        group = entry["menu"][0]
        out.append(entry["name"])
    return out


def strip_sections():
    """((section, ((label, command), ...)), ...) in strip order."""
    out = []
    for section in STRIP_SECTIONS:
        tools = [e for e in COMMANDS if e["section"] == section]
        tools.sort(key=lambda e: e["strip_order"])
        out.append((section,
                    tuple((e["label"], e["name"]) for e in tools)))
    return tuple(out)


def strip_commands():
    """Every strip tool command, section order (shown + overflow)."""
    return tuple(name for _section, tools in strip_sections()
                 for _label, name in tools)


def panel_commands():
    """Strip tools that open a panel/dock/dialog -- the gate clicks
    every one of these through the strip (shown or More)."""
    return strip_commands()


def _mode_defaults(mode, field):
    pairs = []
    for entry in COMMANDS:
        for entry_mode, order in entry[field]:
            if entry_mode == mode:
                pairs.append((order, entry["name"]))
    pairs.sort()
    return tuple(name for _order, name in pairs)


def strip_default_shown(mode):
    """Default shown subset for ``mode`` (feature / sketch)."""
    if mode not in MODES:
        raise ValueError("unknown strip mode: %r" % (mode,))
    return _mode_defaults(mode, "shown")


def quickbar_defaults(mode):
    """Default S-key quick-bar set for ``mode``."""
    if mode not in QUICKBAR_MODES:
        raise ValueError("unknown quick bar mode: %r" % (mode,))
    return _mode_defaults(mode, "quick")


# R-5 sketch-palette tools.  The palette is the in-context home for
# every create / modify / dimension tool: the shown subset is the
# sketch quick-bar defaults, and the overflow reveals the rest, so
# no sketch tool needs the command palette while sketching.  New
# sketch (entry, not an in-edit tool) and Clean up sketch (already
# the Sketch health section) are deliberately excluded.
_SKETCH_PALETTE_EXCLUDED = ("Modern_CreateSketch",
                            "Modern_SketchCleanup")


def sketch_palette_tools():
    """((label, command, icon), ...) for every in-context sketch
    tool, in menu order.  Pure derivation over the registry."""
    entries = [e for e in COMMANDS
               if e["module"] == _S and e["menu"] is not None
               and e["menu"][0] == 1
               and e["name"] not in _SKETCH_PALETTE_EXCLUDED]
    entries.sort(key=lambda e: e["menu"])
    return tuple((e["label"], e["name"], e["icon"]) for e in entries)


def sketch_palette_default_shown():
    """Default shown subset for the sketch palette: the sketch
    quick-bar defaults, in quick-bar order."""
    tools = set(name for _label, name, _icon in sketch_palette_tools())
    return tuple(name for name in quickbar_defaults("sketch")
                 if name in tools)


# R-4 picker grouping.  Strip sections keep their names; sketch
# commands without a strip section form "Sketch tools"; the
# remaining preference/setup commands form "Setup".  Group order
# is mode-aware (the current view's tools first), but membership
# is not: every registered command appears exactly once in both
# modes, so a tool can be pinned before entering the other view.
_QUICKBAR_PICKER_GROUPS = {
    "feature": STRIP_SECTIONS + ("Sketch tools", "Setup"),
    "sketch": ("Sketch tools", "Sketch", "Solid", "Construct",
               "Modify", "Assembly", "Form", "History",
               "Automation", "Setup"),
    # ASM-9: assembly tools first while an assembly is in edit.
    "assembly": ("Assembly", "Solid", "Sketch", "Construct",
                 "Modify", "Form", "History", "Automation",
                 "Sketch tools", "Setup"),
}


def _quickbar_picker_group(entry):
    if entry["section"] is not None:
        return entry["section"]
    if entry["module"] == _S:
        return "Sketch tools"
    return "Setup"


def quickbar_picker_groups(mode="feature"):
    """((group, ((label, command), ...)), ...) for the R-4 Add…
    picker: all registered commands, exactly once, grouped for
    ``mode``.  Pure derivation; D8 availability is a UI filter."""
    if mode not in QUICKBAR_MODES:
        raise ValueError("unknown quick bar mode: %r" % (mode,))
    grouped = dict((group, []) for group in _QUICKBAR_PICKER_GROUPS[mode])
    for entry in COMMANDS:
        grouped[_quickbar_picker_group(entry)].append(entry)
    out = []
    for group in _QUICKBAR_PICKER_GROUPS[mode]:
        entries = grouped[group]
        if group in STRIP_SECTIONS:
            entries.sort(key=lambda e: e["strip_order"])
        else:
            entries.sort(
                key=lambda e: e["menu"] if e["menu"] is not None
                else (999, 999))
        out.append((group, tuple((e["label"], e["name"])
                                  for e in entries)))
    return tuple(out)


def icon_table():
    """Fallback icon per command (the command's own GetResources
    Pixmap wins when registered; this covers buttons built before
    registration)."""
    table = dict(STOCK_ICONS)
    for entry in COMMANDS:
        if entry["icon"]:
            table[entry["name"]] = entry["icon"]
    return table


def guided_edit_kind():
    """Feature TypeId -> guided panel kind (timeline/tree Edit)."""
    out = {}
    for entry in COMMANDS:
        for type_id in entry["edit_types"]:
            out[type_id] = entry["panel"]
    return out


def guided_edit_command_label():
    """Panel kind -> snapshot command label ("Modern Extrude")."""
    return dict((e["panel"], "Modern " + e["label"])
                for e in COMMANDS
                if e["panel"] and (e["edit_types"] or e["reopen"]))


def reopen_panel_classes():
    """Guided-edit panel kind -> panel class name (the reopen
    map; kinds with edit TypeIds re-open, plus the R-11 Split
    Body panel whose Pocket TypeId is shared)."""
    return dict((e["panel"], e["panel_cls"])
                for e in COMMANDS
                if e["panel"] and e["panel_cls"]
                and (e["edit_types"] or e["reopen"]))


def panel_class(entry):
    """(module, class) names for a registry entry's panel."""
    if not entry or not entry.get("panel_cls"):
        return None
    return (entry.get("panel_module") or "ModernDisplayGuided",
            entry["panel_cls"])


def toggle_controls_command(toggle, command):
    """True when ``toggle`` hides ``command`` while off."""
    return bool(toggle) and command in toggle.get("controls", ())


def toggle(toggle_id):
    return _TOGGLE_BY_ID.get(toggle_id)


def settings_toggles():
    """Every toggle in the one Settings home (R-13), in
    registry order.  The Settings popup renders exactly this
    list, grouped by ``settings_groups`` -- a switch added to
    the registry appears there with no second list to update."""
    return tuple(t for t in TOGGLES if t["strip_setting"])


def strip_toggles():
    """Back-compatible name for ``settings_toggles``."""
    return settings_toggles()


def settings_groups():
    """((group, (toggle, ...)), ...) for the Settings home:
    groups in SETTINGS_GROUPS order, toggles in registry
    order within each group, empty groups dropped."""
    out = []
    for group in SETTINGS_GROUPS:
        members = tuple(t for t in settings_toggles()
                        if t["group"] == group)
        if members:
            out.append((group, members))
    return tuple(out)


def toggles_for_command(name):
    """Every toggle entry gating ``name``'s visibility (ASM-2:
    the guided joint entry has two; most tools have one)."""
    entry = _BY_NAME.get(name)
    if entry is None:
        return ()
    return tuple(_TOGGLE_BY_ID[tid] for tid in entry["toggles"]
                 if tid in _TOGGLE_BY_ID)


def toggle_for_command(name):
    """First toggle entry gating ``name``'s visibility, or None."""
    toggles = toggles_for_command(name)
    return toggles[0] if toggles else None


def coverage_errors():
    """Registry self-check (pure): a list of problems, empty when
    the registry is coherent.  The gate asserts this is empty, so
    a future panel added to one list but not the registry -- the
    drift that hid Pattern/Mirror/Loft/Sweep -- fails loudly."""
    errors = []
    names = [e["name"] for e in COMMANDS]
    if len(names) != len(set(names)):
        errors.append("duplicate command names")
    known = set(names)
    for entry in COMMANDS:
        if entry["section"] is not None \
                and entry["section"] not in STRIP_SECTIONS:
            errors.append("%s: unknown strip section %r"
                          % (entry["name"], entry["section"]))
        if entry["panel"] and not entry["panel_cls"]:
            errors.append("%s: panel without panel class"
                          % entry["name"])
        if entry["panel"] and entry["section"] is None:
            errors.append("%s: panel not strip-reachable"
                          % entry["name"])
        for tid in entry["toggles"]:
            if tid not in _TOGGLE_BY_ID:
                errors.append("%s: unknown toggle %r"
                              % (entry["name"], tid))
        for field in ("shown", "quick"):
            valid_modes = MODES if field == "shown" \
                else QUICKBAR_MODES
            for mode, _order in entry[field]:
                if mode not in valid_modes:
                    errors.append("%s: unknown %s mode %r"
                                  % (entry["name"], field, mode))
                if field == "shown" and entry["section"] is None:
                    errors.append("%s: shown by default but not a "
                                  "strip tool" % entry["name"])
    for name in menu_commands():
        if name != "Separator" and name not in known:
            errors.append("menu names unregistered %s" % name)
    for mode in MODES:
        for name in strip_default_shown(mode):
            if name not in known:
                errors.append("strip %s default unregistered %s"
                              % (mode, name))
    for mode in QUICKBAR_MODES:
        for name in quickbar_defaults(mode):
            if name not in known:
                errors.append("quick bar %s default unregistered %s"
                              % (mode, name))
    for mode in QUICKBAR_MODES:
        picker = [name for _group, entries
                  in quickbar_picker_groups(mode)
                  for _label, name in entries]
        if sorted(picker) != sorted(names):
            errors.append(
                "quick bar %s picker does not list every "
                "registered command exactly once" % mode)
    palette_tools = [name for _label, name, _icon
                     in sketch_palette_tools()]
    if len(palette_tools) != len(set(palette_tools)):
        errors.append("duplicate sketch palette tools")
    for name in palette_tools:
        if name not in known:
            errors.append("sketch palette tool unregistered %s" % name)
    for name in sketch_palette_default_shown():
        if name not in palette_tools:
            errors.append(
                "sketch palette default %s is not a palette tool"
                % name)
    toggle_ids = [t["id"] for t in TOGGLES]
    if len(toggle_ids) != len(set(toggle_ids)):
        errors.append("duplicate toggle ids")
    for t in TOGGLES:
        for controlled in t["controls"]:
            if controlled not in known:
                errors.append("toggle %s controls unregistered %s"
                              % (t["id"], controlled))
        # R-13: one Settings home -- every toggle renders there,
        # in a named group, with a unique widget name.
        if not t["strip_setting"]:
            errors.append("toggle %s missing from Settings home"
                          % t["id"])
        if t["group"] not in SETTINGS_GROUPS:
            errors.append("toggle %s in unknown Settings group %r"
                          % (t["id"], t["group"]))
    object_names = [t["object_name"] for t in TOGGLES]
    if len(object_names) != len(set(object_names)):
        errors.append("duplicate toggle object names")
    kinds = [e["panel"] for e in COMMANDS if e["panel"]]
    if len(kinds) != len(set(kinds)):
        errors.append("duplicate panel kinds")
    return errors
