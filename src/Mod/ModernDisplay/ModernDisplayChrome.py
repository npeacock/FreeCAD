# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modern chrome layout (UI-1 to UI-11): toggleable chrome shell.

When the ``modern_chrome`` switch is ON (default OFF), the main
window takes the modern layout experienced designers expect: a
ribbon with workspace tabs across the top, a browser tree on the
left, the existing timeline along the bottom, and the stock
menus, toolbars and docks hidden.  When it is OFF nothing here
runs and the window is exactly as before; turning it off again
restores the visibility snapshot taken when it was turned on.

This is a chrome layer over the existing commands: ribbon
buttons run the same registered ``Modern_*`` commands the task
strip runs, in the reference panel order recorded in the clone
plan.  Tools with no guided equivalent yet are shown disabled
with a plain-words reason (R-12), never as silent placeholders
that pretend to work.

UI-2 adds ribbon sizing behind its own switch
(``modern_chrome_sizing``, default ON): large first tool per
panel, compact rest, panel name + chevron opening the full
panel list, vertical rules between panels, and measured
collapse so all panels fit the window with no sideways
scrolling.  Sizing OFF is the UI-1 ribbon exactly.

UI-3 adds the application bar above the ribbon tab row
(switch ``modern_chrome_appbar``, default ON): file menu,
save, undo and redo, open-document tabs with an unsaved
marker, a new-document button, the workspace label, help
and Settings, all mapped to the real standard commands
where they exist and disabled with a plain-words reason
where they do not.  Settings and the view-cube placeholder
move from the tab row into the bar, so the tab row is tabs
only and its minimum width shrinks.  Application bar OFF
is the UI-2 ribbon exactly: the bar hides and Settings and
the view-cube placeholder return to the tab row.

UI-4 completes the browser (switch
``modern_chrome_browser``, default ON): a BROWSER header,
eye visibility toggles, Document Settings and Named Views
nodes, the origin under its body with its planes and axes,
a right-click menu (show or hide, isolate with a way back,
make active, rename, move up or down, delete through the
delete guard), active-body highlighting, and drag reorder
where the model allows it (features in a body relink their
solid chain and must still rebuild, or the move is refused
in plain words and undone).  Browser tools OFF is the UI-3
browser exactly: one column, no header, no eyes, no extra
nodes, no context menu, no drag.

UI-5 adds the view cube and navigation bar (switch
``modern_chrome_viewcube``, default ON): a drawn-by-us cube
at the top right of the canvas (labelled faces, coloured
axis triad, click a face/edge/corner to snap, drag to
orbit, home button) and a floating navigation pill at the
bottom centre (orbit, fit, pan, zoom, display settings,
views, grid and windows, each real or disabled with a
plain-words reason).  The canvas's own navigation cube is
hidden while ours is up and restored exactly when the
switch or the chrome goes off.  OFF is the UI-4 window
exactly, honest placeholder label back in the ribbon.

UI-6 adds the contextual Sketch tab (switch
``modern_chrome_sketch_tab``, default ON): entering sketch
edit appends a Sketch tab after Automation and makes it
current, with Create / Modify / Constraints / Dimensions /
Configure / Inspect / Insert / Select / Finish Sketch
panels in reference order, mapped to the existing sketch
tools (constraint buttons arm the same constraint modes the
sketch palette arms; unbuilt tools are disabled with a
plain-words reason).  Finish Sketch is the prominent green
end panel and really closes the edit.  Finishing restores
the tab that was current before the sketch.  The sketch
palette stays as the right-hand dock while sketching (and
is the fallback when the chrome or this switch is off);
the stock sketch task dock, which floats over the canvas,
is hidden while the Sketch tab is up (a guided panel still
gets it) and returns when the switch goes off.
While sketching, the view cube flattens to the facing
plane label (TOP / FRONT / RIGHT, or SKETCH on an angled
plane); clicking it looks straight at the sketch plane.
OFF is the UI-5 window exactly: no Sketch tab, the ribbon
keeps its tab in sketch edit, and the cube stays a cube.

UI-7 adds the marking menu (switch
``modern_chrome_marking_menu``, default ON): right-click on
the canvas opens a radial menu at the cursor (Repeat, Press
Pull, Redo, Hole, Sketch, Move/Copy, Undo, Delete clockwise
from the top) with a linear menu below it, contextual to
what is under the cursor or selected (face, edge, sketch,
body, nothing, sketch edit, open panel).  Click a slot, or
press and drag through it, to run a real command; Esc or a
click away dismisses.  Only canvas right-clicks are claimed,
and only while the chrome and this switch are on, so the
browser tree, timeline and S quick bar keep their own
behaviour and OFF is the UI-6 window exactly.

UI-8 adds dialog placement and panel chrome (switch
``modern_chrome_panel_placement``, default ON): a guided
panel sits at the right edge of the view below the ribbon,
titled with the tool name, with its own OK and Cancel
buttons at the bottom right and a chevron that really
collapses the panel to a narrow strip and expands it back.
The Form panel docks at the same right edge.  There is no
pin: nothing honest to pin to yet, so no pin is shown.
Placement is presentation only -- panel logic, picking and
preview are untouched, and the marking menu OK/Cancel still
click the panel's own buttons.  OFF (or chrome OFF) restores
the earlier panel placement, title and button position
exactly; turning the chrome off with a panel open keeps the
panel open in its earlier placement, and turning it back on
places it at the right edge again.

UI-9 adds drawn-by-us tool icons (switch
``modern_chrome_icons``, default ON): every ribbon tool --
large, compact and in its panel dropdown, including tools
that are not available yet and so had no picture at all --
the application bar and the marking menu get original flat
icons in the reference colour language (blue solids, grey
construction geometry, orange accents), drawn as SVG paths
in ``ModernDisplayIcons`` and rendered at the size shown.
Compact tools are picture-only, so no tool name is ever
wrapped mid-word.  OFF restores the UI-8 icons exactly:
the earlier command pictures, name-only compact tools
where a tool had no picture, and text-only application
bar and marking menu.

UI-10 populates the remaining tabs' tools (switch
``modern_chrome_remaining_tabs``, default ON): Surface,
Mesh, Sheet Metal, Plastic, Manage, Utilities and
Automation carry their reference panels and tools, mapped
to a real command wherever one already exists in this
build and disabled with a plain-words reason wherever
none does -- no fakes, no silent drops.  OFF restores
the UI-9 tabs exactly, tool for tool.  The Solid and
Sketch tabs are unchanged either way.

UI-11 adds the assembly environment chrome (switch
``modern_chrome_assembly``, default ON): the Assemble
panel is complete in reference order, mapped to the
guided assembly commands (As-built Joint opens the joint
panel with As-built ticked; Show Joint Origins shows or
hides every joint origin).  Contact Sets and Enable
Contact Sets are real tools behind their own switch
(see below).  The browser shows an
assembly as a component tree -- linked instances with
their instance number and the definition they link to,
a Relationships folder holding the joints (eye = joint
origin shown or hidden), grounded and suppressed state
in plain words, the active assembly and component
highlighted, and right-click Make active / Edit joint /
Drive joint entry points.  While an assembly is active
the timeline groups its components and relationships
(see the timeline module).  New components default to
a separate file (Q-ASM1); the panel choice to create one in
this document remains, and an explicit earlier choice is
respected.  OFF restores the UI-10
window exactly: the earlier Assemble panel, the earlier
browser component list, and the body timeline.

The Manage, Utilities and Automation panels follow the
owner's own screenshots of his setup (2026-12-19), under
the same remaining-tabs switch: Manage is Assign /
Release / BOM / Process Management / Task Management,
Utilities is Make / Nest / Add-Ins / Utility, an
unlabelled row of checking icons, then Inspect / Create
PMI / Select / Save to FBX File, and Automation is
Add-Ins / System Modeler with the rest of the ribbon
empty.  The screenshots show panels, not dropdowns, so
each panel's tool list is ours: every earlier tool on
those tabs is kept under its best-fit panel, and a panel
with no real command behind it is disabled with a
plain-words reason.  Switch OFF restores the earlier
Manage / Utilities / Automation panels exactly (the
other remaining tabs keep their earlier off state);
switch back ON restores the corrected panels.  The
browser's Document Settings rows read the document's
own units ("Units: mm, kg" style) and "Part Design".

Press Pull (Solid, Modify panel) runs for real: the ribbon
tool and the marking-menu slot share one path into the guided
Extrude panel (join pulls a face or sketch region out, cut
pushes it in), a face or region selected beforehand is the
panel profile at once, and the panel is titled Press Pull at
the UI-8 right-edge placement.  The ribbon tool greys only
when there is genuinely nothing to push or pull (no document,
no solid or sketch yet, a sketch in edit, or another panel
open), with the reason in plain words; with a solid present
and nothing selected it stays live and the panel waits for a
face or region pick, exactly as Extrude does.  No new switch:
the chrome switches already govern the ribbon and the marking
menu, and nothing outside the chrome changes.

Gui-layer Python only.  No App changes, no C++, no new link
dependency: this module imports the registry leaf and, at call
time, the task strip (for its Settings popup) and timeline.
"""

import FreeCAD as App

import ModernDisplayRegistry as _Registry

RIBBON_DOCK_OBJECT_NAME = "ModernChromeRibbonDock"
RIBBON_DOCK_TITLE = "Modern Ribbon"
BROWSER_DOCK_OBJECT_NAME = "ModernChromeBrowserDock"
BROWSER_DOCK_TITLE = "Browser"

# Docks that stay visible in chrome mode (ours).  The task strip
# is replaced by the ribbon; the sketch palette is hidden at
# takeover but appears when a sketch enters edit (UI-6: it
# stays beside the Sketch tab, as in the reference layout).
_KEEP_VISIBLE_DOCKS = (
    RIBBON_DOCK_OBJECT_NAME,
    BROWSER_DOCK_OBJECT_NAME,
    "ModernTimeline",
)

# ---------------------------------------------------------------------------
# Ribbon data: tabs -> panels -> tools, in reference order (see
# Modern-Chrome-Clone-Plan.md for the cited inventory).  A tool
# is (label, command-or-None, reason-or-None): a command runs
# the registered Modern_* command; None means no guided
# equivalent yet and the button is disabled with the reason as
# its tooltip.
# ---------------------------------------------------------------------------

_NOT_YET = "Not available yet in the modern tools."

# Shared panels (same panel row repeats across modelling
# tabs in the reference layout).
_ASSEMBLE_PANEL = ("Assemble", (
    ("New Component", "Modern_AssemblyNewComponent", None),
    ("Joint", "Modern_AssemblyJoint", None),
    ("As-built Joint", None, _NOT_YET),
    ("Joint Origin", None, _NOT_YET),
    ("Rigid Group", "Modern_AssemblyRigidGroup", None),
    ("Ground", "Modern_AssemblyGround", None),
    ("Drive Joints", "Modern_AssemblyDrive", None),
    ("Motion Link", "Modern_AssemblyJointRatio", None),
    ("Tangent Relationship", "Modern_AssemblyJointTangent", None),
    ("Contact Sets", None, _NOT_YET),
    ("Enable Contact Sets", None, _NOT_YET),
))
_CONFIGURE_PANEL = ("Configure", (
    ("Configure Component", None, _NOT_YET),
    ("Configuration Table", None, _NOT_YET),
))
_CONSTRUCT_PANEL = ("Construct", (
    ("Offset Plane", "Modern_OffsetPlane", None),
    ("Plane at Angle", "Modern_OffsetPlane", None),
    ("Tangent Plane", None, _NOT_YET),
    ("Midplane", None, _NOT_YET),
    ("Axis Through Cylinder", None, _NOT_YET),
    ("Axis Perpendicular", None, _NOT_YET),
    ("Axis Through Two Planes", None, _NOT_YET),
    ("Axis Through Two Points", None, _NOT_YET),
    ("Axis Through Edge", None, _NOT_YET),
    ("Point at Vertex", None, _NOT_YET),
    ("Point Through Two Edges", None, _NOT_YET),
    ("Point Through Three Planes", None, _NOT_YET),
    ("Point at Center", None, _NOT_YET),
    ("Point at Edge and Plane", None, _NOT_YET),
    ("Point Along Path", None, _NOT_YET),
))
_INSPECT_PANEL = ("Inspect", (
    ("Measure", None, _NOT_YET),
    ("Interference", "Modern_AssemblyInterference", None),
    ("Curvature Comb Analysis", None, _NOT_YET),
    ("Draft Analysis", None, _NOT_YET),
    ("Zebra Analysis", None, _NOT_YET),
    ("Curvature Map Analysis", None, _NOT_YET),
    ("Accessibility Analysis", None, _NOT_YET),
    ("Section Analysis", None, _NOT_YET),
    ("Center of Mass", None, _NOT_YET),
    ("Component Color Cycling", None, _NOT_YET),
))
_INSERT_PANEL = ("Insert", (
    ("Insert Component", "Modern_AssemblyInsert", None),
    ("Insert Fastener", None, _NOT_YET),
    ("Decal", None, _NOT_YET),
    ("Canvas", None, _NOT_YET),
    ("Insert Mesh", None, _NOT_YET),
    ("Insert SVG", None, _NOT_YET),
    ("Insert DXF", None, _NOT_YET),
    ("Insert McMaster-Carr Component", None, _NOT_YET),
    ("Insert a manufacturer part", None, _NOT_YET),
    ("Insert TraceParts Component", None, _NOT_YET),
))
_SELECT_PANEL = ("Select", (
    ("Selection Filters", None, _NOT_YET),
    ("Selection Sets", None, _NOT_YET),
))
# Press Pull is a pseudo-command handled in
# _run_ribbon_command (like the UI-11 assembly entries): it
# opens the guided Extrude panel through run_press_pull, so a
# selected face or sketch region is the profile at once.
_PRESS_PULL_COMMAND = "ModernChromePressPull"
_PRESS_PULL_TOOLTIP = (
    "Press Pull: push or pull a face or sketch region. "
    "Select a face first, or pick one in the panel. "
    "Tick Reversed in the panel to push into the solid.")
_MODIFY_PANEL = ("Modify", (
    ("Press Pull", _PRESS_PULL_COMMAND, None),
    ("Fillet", "Modern_Fillet", None),
    ("Chamfer", "Modern_Chamfer", None),
    ("Shell", "Modern_Shell", None),
    ("Draft", None, _NOT_YET),
    ("Scale", None, _NOT_YET),
    ("Combine", None, _NOT_YET),
    ("Offset Face", None, _NOT_YET),
    ("Replace Face", None, _NOT_YET),
    ("Split Face", None, _NOT_YET),
    ("Split Body", "Modern_SplitBody", None),
    ("Silhouette Split", None, _NOT_YET),
    ("Move/Copy", None, _NOT_YET),
    ("Align", None, _NOT_YET),
    ("Delete", None, _NOT_YET),
    ("Physical Material", None, _NOT_YET),
    ("Appearance", None, _NOT_YET),
    ("Manage Materials", None, _NOT_YET),
    ("Change Parameters", None, _NOT_YET),
))

RIBBON_TABS = (
    ("Solid", (
        ("Create", (
            ("New Component", "Modern_AssemblyNewComponent", None),
            ("Create Sketch", "Modern_CreateSketch", None),
            ("Create Form", "Modern_Form", None),
            ("Derive", None, _NOT_YET),
            ("Extrude", "Modern_Extrude", None),
            ("Revolve", "Modern_Revolve", None),
            ("Sweep", "Modern_Sweep", None),
            ("Loft", "Modern_Loft", None),
            ("Rib", None, _NOT_YET),
            ("Web", None, _NOT_YET),
            ("Emboss", None, _NOT_YET),
            ("Hole", "Modern_Hole", None),
            ("Thread", None, _NOT_YET),
            ("Box", None, _NOT_YET),
            ("Cylinder", None, _NOT_YET),
            ("Sphere", None, _NOT_YET),
            ("Torus", None, _NOT_YET),
            ("Coil", None, _NOT_YET),
            ("Pipe", None, _NOT_YET),
            ("Pattern", "Modern_Pattern", None),
            ("Mirror", "Modern_Mirror", None),
            ("Thicken", None, _NOT_YET),
            ("Boundary Fill", None, _NOT_YET),
            ("Create Base Feature", None, _NOT_YET),
            ("Create PCB", None, _NOT_YET),
        )),
        _MODIFY_PANEL,
        _ASSEMBLE_PANEL,
        _CONFIGURE_PANEL,
        _CONSTRUCT_PANEL,
        _INSPECT_PANEL,
        _INSERT_PANEL,
        _SELECT_PANEL,
    )),
    ("Surface", (
        ("Create", (
            ("Create Sketch", "Modern_CreateSketch", None),
            ("Extrude", "Modern_Extrude", None),
            ("Revolve", "Modern_Revolve", None),
            ("Sweep", "Modern_Sweep", None),
            ("Loft", "Modern_Loft", None),
            ("Create Form", "Modern_Form", None),
            ("Patch", None, _NOT_YET),
            ("Offset", None, _NOT_YET),
            ("Ruled", None, _NOT_YET),
        )),
        ("Modify", (
            ("Trim", None, _NOT_YET),
            ("Extend", None, _NOT_YET),
            ("Stitch", None, _NOT_YET),
            ("Unstitch", None, _NOT_YET),
            ("Reverse Normal", None, _NOT_YET),
            ("Thicken", None, _NOT_YET),
        )),
        _ASSEMBLE_PANEL,
        _CONFIGURE_PANEL,
        _CONSTRUCT_PANEL,
        _INSPECT_PANEL,
        _INSERT_PANEL,
        _SELECT_PANEL,
    )),
    ("Mesh", (
        ("Create", (
            ("Create Mesh Section Sketch", None, _NOT_YET),
            ("Create Face Groups", None, _NOT_YET),
        )),
        ("Prepare", (
            ("Generate Face Groups", None, _NOT_YET),
            ("Direct Edit", None, _NOT_YET),
        )),
        ("Modify", (
            ("Reduce", None, _NOT_YET),
            ("Smooth", None, _NOT_YET),
            ("Remesh", None, _NOT_YET),
            ("Erase and Fill", None, _NOT_YET),
            ("Plane Cut", None, _NOT_YET),
            ("Combine", None, _NOT_YET),
            ("Separate", None, _NOT_YET),
            ("Convert Mesh", None, _NOT_YET),
        )),
        _ASSEMBLE_PANEL,
        _CONFIGURE_PANEL,
        _CONSTRUCT_PANEL,
        _INSPECT_PANEL,
        _INSERT_PANEL,
        _SELECT_PANEL,
        ("Export", (
            ("Export Mesh", None, _NOT_YET),
        )),
    )),
    ("Sheet Metal", (
        ("Create", (
            ("Create Sketch", "Modern_CreateSketch", None),
            ("Flange", None, _NOT_YET),
            ("Bend", None, _NOT_YET),
        )),
        ("Modify", (
            ("Rip", None, _NOT_YET),
            ("Unfold", None, _NOT_YET),
            ("Refold", None, _NOT_YET),
            ("Create Flat Pattern", None, _NOT_YET),
            ("Sheet Metal Rules", None, _NOT_YET),
        )),
        _ASSEMBLE_PANEL,
        _CONFIGURE_PANEL,
        _CONSTRUCT_PANEL,
        _INSPECT_PANEL,
        _INSERT_PANEL,
        _SELECT_PANEL,
    )),
    ("Plastic", (
        ("Setup", (
            ("Plastic Rules", None, _NOT_YET),
        )),
        ("Create", (
            ("Create Sketch", "Modern_CreateSketch", None),
            ("Extrude", "Modern_Extrude", None),
            ("Revolve", "Modern_Revolve", None),
            ("Sweep", "Modern_Sweep", None),
            ("Loft", "Modern_Loft", None),
            ("Rib", None, _NOT_YET),
            ("Boss", None, _NOT_YET),
            ("Snap Fit", None, _NOT_YET),
            ("Rest", None, _NOT_YET),
            ("Lip", None, _NOT_YET),
        )),
        ("Modify", (
            ("Shell", "Modern_Shell", None),
            ("Draft", None, _NOT_YET),
            ("Fillet", "Modern_Fillet", None),
            ("Chamfer", "Modern_Chamfer", None),
        )),
        _ASSEMBLE_PANEL,
        _CONSTRUCT_PANEL,
        _INSPECT_PANEL,
        _INSERT_PANEL,
        _SELECT_PANEL,
    )),
    ("Manage", (
        ("Settings", (
            ("Modern Display settings",
             "ModernDisplay_Settings", None),
            ("Key map", "ModernDisplay_KeyMap", None),
            ("Command palette",
             "ModernDisplay_CommandPalette", None),
        )),
        ("History", (
            ("Versions", "Modern_Versions", None),
            ("Macros", "Modern_Macros", None),
        )),
        ("Inspect", (
            ("Assembly diagnostics",
             "Modern_AssemblyDiagnostics", None),
            ("Bill of materials", "Modern_AssemblyBom", None),
        )),
    )),
    ("Utilities", (
        ("Make", (
            ("3D Print", None, _NOT_YET),
        )),
        ("Add-Ins", (
            ("Scripts and Add-Ins", None, _NOT_YET),
        )),
    )),
    ("Automation", (
        ("Automation", (
            ("Macros", "Modern_Macros", None),
        )),
    )),
)

# ---------------------------------------------------------------------------
# UI-10 remaining tabs' tools (switch
# ``modern_chrome_remaining_tabs``, default ON).  RIBBON_TABS
# above stays the UI-9 set exactly, so switching UI-10 OFF
# restores the UI-9 ribbon tool for tool.  With the switch
# ON, the Surface / Mesh / Sheet Metal / Plastic / Manage /
# Utilities / Automation tabs use the panels below: the
# reference panel and tool order from the inventory, mapped
# to a real command wherever one already exists in this
# build, and disabled with a plain-words reason wherever
# none does.  Nothing is faked and nothing is silently
# dropped: a tool with no equivalent stays visible and
# says why.  Manage / Utilities / Automation contents were
# never captured in the inventory sources, so those three
# tabs are the best inventory read and are flagged for
# Neal's screenshots in the UI-10 results.
#
# A mapped tool that is not one of the modern commands
# carries a "ModernChromeExisting:<module>:<command>"
# pseudo-command: running it loads the module that
# registers the command (no workbench switch of ours),
# runs the real command, then returns to the modern
# workbench, because those commands switch the active
# workbench themselves (measured) and the chrome is home.
# The command's own dialog stays open across that return
# (measured), in the Tasks dock the guard already keeps
# while a dialog is open.
# ---------------------------------------------------------------------------

_EXISTING_COMMAND_PREFIX = "ModernChromeExisting:"


def _existing(module, command):
    return _EXISTING_COMMAND_PREFIX + module + ":" + command


_SHEET_METAL_NOT_YET = (
    "Sheet metal tools are not in this build yet, so this "
    "cannot be made here yet.")
_CONFIGURE_NOT_YET = (
    "Configurations are not available yet in the modern "
    "tools, so there is no table of variants to edit yet.")
_CONSTRUCT_NOT_YET = (
    "This construction geometry is not available yet in "
    "the modern tools. Offset Plane and Plane at Angle "
    "in this panel are available.")
_ANALYSIS_NOT_YET = (
    "This analysis view is not available yet in the "
    "modern tools. Measure and Section Analysis in this "
    "panel are available.")
_CATALOGUE_NOT_YET = (
    "Bringing in a catalogue part is not available yet: "
    "there is no parts catalogue connected to this build.")

_ASSEMBLE_PANEL_UI10 = ("Assemble", (
    ("New Component", "Modern_AssemblyNewComponent", None),
    ("Joint", "Modern_AssemblyJoint", None),
    ("As-built Joint", None,
     "Making a joint from parts already in place is not "
     "available yet. Joint in this panel makes a joint "
     "and moves the parts to meet."),
    ("Joint Origin", None,
     "Placing a joint origin by hand is not available "
     "yet. Joint places its origin from the faces or "
     "edges you pick."),
    ("Rigid Group", "Modern_AssemblyRigidGroup", None),
    ("Ground", "Modern_AssemblyGround", None),
    ("Drive Joints", "Modern_AssemblyDrive", None),
    ("Motion Link", "Modern_AssemblyJointRatio", None),
    ("Tangent Relationship",
     "Modern_AssemblyJointTangent", None),
    ("Contact Sets", None,
     "Contact sets are not available yet in the modern "
     "tools, so parts do not stop against each other "
     "when driven."),
    ("Enable Contact Sets", None,
     "Contact sets are not available yet in the modern "
     "tools, so there is nothing to switch on yet."),
))
# UI-11 assembly chrome (switch ``modern_chrome_assembly``,
# default ON): the complete Assemble panel.  Reference
# order first (new/insert component, joint family, rigid
# group, ground, drive, motion link, tangent), then the
# remaining guided assembly entry points, then contact
# sets disabled with a plain-words reason.  As-built Joint
# and Show Joint Origins are pseudo-commands handled in
# _run_ribbon_command: the first opens the guided joint
# panel with As-built ticked, the second shows or hides
# every joint origin in the active document.
_AS_BUILT_JOINT_COMMAND = "ModernChromeAsBuiltJoint"
_JOINT_ORIGINS_COMMAND = "ModernChromeJointOrigins"
_ASSEMBLE_PANEL_UI11 = ("Assemble", (
    ("New Component", "Modern_AssemblyNewComponent", None),
    ("Insert Component", "Modern_AssemblyInsert", None),
    ("Joint", "Modern_AssemblyJoint", None),
    ("As-built Joint", _AS_BUILT_JOINT_COMMAND, None),
    ("Joint Origin", None,
     "Placing a joint origin by hand is not available "
     "yet. Joint places its origin from the faces or "
     "edges you pick, and Show Joint Origins in this "
     "panel shows or hides those origins."),
    ("Show Joint Origins", _JOINT_ORIGINS_COMMAND, None),
    ("Rigid Group", "Modern_AssemblyRigidGroup", None),
    ("Ground", "Modern_AssemblyGround", None),
    ("Drive Joints", "Modern_AssemblyDrive", None),
    ("Motion Link", "Modern_AssemblyJointRatio", None),
    ("Tangent Relationship",
     "Modern_AssemblyJointTangent", None),
    ("Suppress Joints", "Modern_AssemblySuppress", None),
    ("Pattern Component", "Modern_AssemblyPattern", None),
    ("Mirror Component", "Modern_AssemblyMirror", None),
    ("Exploded View", "Modern_AssemblyExploded", None),
    ("Snapshot", "Modern_AssemblySnapshot", None),
    ("Isolate Component", "Modern_AssemblyIsolate", None),
    ("Bill of Materials", "Modern_AssemblyBom", None),
    ("Assembly Diagnostics",
     "Modern_AssemblyDiagnostics", None),
    ("Interference", "Modern_AssemblyInterference", None),
    ("Simulation", "Modern_AssemblySimulation", None),
    ("Contact Sets", None,
     "Contact sets are not available yet in the modern "
     "tools, so parts do not stop against each other "
     "when driven."),
    ("Enable Contact Sets", None,
     "Contact sets are not available yet in the modern "
     "tools, so there is nothing to switch on yet."),
))
# Contact sets (switch ``modern_chrome_contact_sets``,
# default ON within chrome): the last two Assemble tools
# become real -- Contact Sets opens the guided set panel,
# Enable Contact Sets flips the stored per-assembly flag.
# Switch OFF restores the UI-11 panel above exactly.
_ASSEMBLE_PANEL_CONTACT = ("Assemble", tuple(
    (label,
     "Modern_AssemblyContactSets"
     if label == "Contact Sets" else
     "Modern_AssemblyEnableContactSets"
     if label == "Enable Contact Sets" else command,
     None if label in ("Contact Sets",
                       "Enable Contact Sets") else reason)
    for label, command, reason in _ASSEMBLE_PANEL_UI11[1]))
_CONFIGURE_PANEL_UI10 = ("Configure", (
    ("Configure Component", None, _CONFIGURE_NOT_YET),
    ("Configuration Table", None, _CONFIGURE_NOT_YET),
))
# Configurations (switch ``modern_chrome_configurations``,
# default ON within chrome): both Configure tools become
# real -- Configure Component and Configuration Table open
# the guided configuration table panel.  Switch OFF
# restores the disabled panels above (and the UI-1 /
# Sketch-tab panel) exactly, reason for reason.
_CONFIGURE_PANEL_REAL = ("Configure", (
    ("Configure Component", "Modern_ConfigureComponent",
     None),
    ("Configuration Table", "Modern_ConfigurationTable",
     None),
))
_CONSTRUCT_PANEL_UI10 = ("Construct", (
    ("Offset Plane", "Modern_OffsetPlane", None),
    ("Plane at Angle", "Modern_OffsetPlane", None),
    ("Tangent Plane", None, _CONSTRUCT_NOT_YET),
    ("Midplane", None, _CONSTRUCT_NOT_YET),
    ("Axis Through Cylinder", None, _CONSTRUCT_NOT_YET),
    ("Axis Perpendicular", None, _CONSTRUCT_NOT_YET),
    ("Axis Through Two Planes", None, _CONSTRUCT_NOT_YET),
    ("Axis Through Two Points", None, _CONSTRUCT_NOT_YET),
    ("Axis Through Edge", None, _CONSTRUCT_NOT_YET),
    ("Point at Vertex", None, _CONSTRUCT_NOT_YET),
    ("Point Through Two Edges", None, _CONSTRUCT_NOT_YET),
    ("Point Through Three Planes", None,
     _CONSTRUCT_NOT_YET),
    ("Point at Center", None, _CONSTRUCT_NOT_YET),
    ("Point at Edge and Plane", None, _CONSTRUCT_NOT_YET),
    ("Point Along Path", None, _CONSTRUCT_NOT_YET),
))
_INSPECT_PANEL_UI10 = ("Inspect", (
    ("Measure", _existing("", "Std_Measure"), None),
    ("Interference", "Modern_AssemblyInterference", None),
    ("Curvature Comb Analysis", None, _ANALYSIS_NOT_YET),
    ("Draft Analysis", None, _ANALYSIS_NOT_YET),
    ("Zebra Analysis", None, _ANALYSIS_NOT_YET),
    ("Curvature Map Analysis", None, _ANALYSIS_NOT_YET),
    ("Accessibility Analysis", None, _ANALYSIS_NOT_YET),
    ("Section Analysis",
     _existing("", "Std_ToggleClipPlane"), None),
    ("Center of Mass",
     _existing("", "Std_MassProperties"), None),
    ("Component Color Cycling", None,
     "Colouring each component differently is not "
     "available yet in the modern tools."),
))
_INSERT_PANEL_UI10 = ("Insert", (
    ("Insert Component", "Modern_AssemblyInsert", None),
    ("Insert Fastener", None,
     "Inserting a fastener from a catalogue is not "
     "available yet: there is no fastener catalogue "
     "connected to this build."),
    ("Decal", None,
     "Placing a decal image on a face is not available "
     "yet in the modern tools."),
    ("Canvas", None,
     "Placing a reference image in the model is not "
     "available yet in the modern tools."),
    ("Insert Mesh",
     _existing("MeshGui", "Mesh_Import"), None),
    ("Insert SVG", _existing("", "Std_Import"), None),
    ("Insert DXF", _existing("", "Std_Import"), None),
    ("Insert McMaster-Carr Component", None,
     _CATALOGUE_NOT_YET),
    ("Insert a manufacturer part", None,
     _CATALOGUE_NOT_YET),
    ("Insert TraceParts Component", None,
     _CATALOGUE_NOT_YET),
))
_SELECT_PANEL_UI10 = ("Select", (
    ("Selection Filters",
     _existing("", "Part_SelectFilter"), None),
    ("Selection Sets", None,
     "Saving a named set of selected things is not "
     "available yet in the modern tools."),
))

REMAINING_TABS_UI10 = (
    ("Surface", (
        ("Create", (
            ("Create Sketch", "Modern_CreateSketch", None),
            ("Extrude", "Modern_Extrude", None),
            ("Revolve", "Modern_Revolve", None),
            ("Sweep", "Modern_Sweep", None),
            ("Loft", "Modern_Loft", None),
            ("Create Form", "Modern_Form", None),
            ("Patch",
             _existing("SurfaceGui", "Surface_Filling"),
             None),
            ("Offset", _existing("", "Part_Offset"), None),
            ("Ruled",
             _existing("", "Part_RuledSurface"), None),
        )),
        ("Modify", (
            ("Trim", None,
             "Trimming a surface with another surface or "
             "a sketch is not available yet in the "
             "modern tools."),
            ("Extend",
             _existing("SurfaceGui",
                       "Surface_ExtendFace"), None),
            ("Fillet", "Modern_Fillet", None),
            ("Stitch",
             _existing("", "Part_CompJoinFeatures"),
             None),
            ("Unstitch",
             _existing(
                 "CompoundTools._CommandExplodeCompound",
                 "Part_ExplodeCompound"), None),
            ("Reverse Normal",
             _existing("", "Part_ReverseShape"), None),
            ("Thicken", _existing("", "Part_Offset"),
             None),
        )),
        _ASSEMBLE_PANEL_UI10,
        _CONFIGURE_PANEL_UI10,
        _CONSTRUCT_PANEL_UI10,
        _INSPECT_PANEL_UI10,
        _INSERT_PANEL_UI10,
        _SELECT_PANEL_UI10,
    )),
    ("Mesh", (
        ("Create", (
            ("Create Mesh Section Sketch", None,
             "Making a sketch from a slice through a "
             "mesh is not available yet in the modern "
             "tools."),
            ("Create Face Groups",
             _existing("MeshGui", "Mesh_Segmentation"),
             None),
        )),
        ("Prepare", (
            ("Generate Face Groups",
             _existing("MeshGui", "Mesh_Segmentation"),
             None),
            ("Direct Edit", None,
             "Pushing and pulling mesh faces directly "
             "is not available yet in the modern "
             "tools. The Modify panel tools work on "
             "the whole mesh."),
        )),
        ("Modify", (
            ("Reduce",
             _existing("MeshGui", "Mesh_Decimating"),
             None),
            ("Smooth",
             _existing("MeshGui", "Mesh_Smoothing"),
             None),
            ("Remesh",
             _existing("MeshGui", "Mesh_RemeshGmsh"),
             None),
            ("Erase and Fill",
             _existing("MeshGui", "Mesh_FillupHoles"),
             None),
            ("Plane Cut",
             _existing("MeshGui", "Mesh_TrimByPlane"),
             None),
            ("Combine",
             _existing("MeshGui", "Mesh_Union"), None),
            ("Separate",
             _existing("MeshGui",
                       "Mesh_SplitComponents"), None),
            ("Convert Mesh",
             _existing("", "Part_ShapeFromMesh"), None),
        )),
        _ASSEMBLE_PANEL_UI10,
        _CONFIGURE_PANEL_UI10,
        _CONSTRUCT_PANEL_UI10,
        _INSPECT_PANEL_UI10,
        _INSERT_PANEL_UI10,
        _SELECT_PANEL_UI10,
        ("Export", (
            ("Export Mesh",
             _existing("MeshGui", "Mesh_Export"), None),
        )),
    )),
    ("Sheet Metal", (
        ("Create", (
            ("Create Sketch", "Modern_CreateSketch", None),
            ("Flange", None, _SHEET_METAL_NOT_YET),
            ("Bend", None, _SHEET_METAL_NOT_YET),
        )),
        ("Modify", (
            ("Rip", None, _SHEET_METAL_NOT_YET),
            ("Fold", None, _SHEET_METAL_NOT_YET),
            ("Unfold", None, _SHEET_METAL_NOT_YET),
            ("Refold", None, _SHEET_METAL_NOT_YET),
            ("Create Flat Pattern", None,
             _SHEET_METAL_NOT_YET),
            ("Sheet Metal Rules", None,
             _SHEET_METAL_NOT_YET),
        )),
        _ASSEMBLE_PANEL_UI10,
        _CONFIGURE_PANEL_UI10,
        _CONSTRUCT_PANEL_UI10,
        _INSPECT_PANEL_UI10,
        _INSERT_PANEL_UI10,
        _SELECT_PANEL_UI10,
    )),
    ("Plastic", (
        ("Setup", (
            ("Plastic Rules", None,
             "Plastic rules are not available yet in "
             "the modern tools, so wall thickness and "
             "draft are set tool by tool for now."),
        )),
        ("Create", (
            ("Create Sketch", "Modern_CreateSketch", None),
            ("Extrude", "Modern_Extrude", None),
            ("Revolve", "Modern_Revolve", None),
            ("Sweep", "Modern_Sweep", None),
            ("Loft", "Modern_Loft", None),
            ("Rib", None,
             "A rib that follows a sketch to the "
             "nearest wall is not available yet in "
             "the modern tools. Extrude makes the "
             "same wall by hand."),
            ("Web", None,
             "A web between two walls is not available "
             "yet in the modern tools. Extrude makes "
             "the same wall by hand."),
            ("Boss", None,
             "A screw boss with its hole and ribs is "
             "not available yet in the modern tools."),
            ("Snap Fit", None,
             "A snap-fit hook and its catch are not "
             "available yet in the modern tools."),
            ("Rest", None,
             "A rest pad for a mating part is not "
             "available yet in the modern tools."),
            ("Lip", None,
             "A lip-and-groove edge around a shell is "
             "not available yet in the modern tools."),
        )),
        ("Modify", (
            ("Shell", "Modern_Shell", None),
            ("Draft",
             _existing("", "PartDesign_Draft"), None),
            ("Fillet", "Modern_Fillet", None),
            ("Chamfer", "Modern_Chamfer", None),
        )),
        _ASSEMBLE_PANEL_UI10,
        _CONSTRUCT_PANEL_UI10,
        _INSPECT_PANEL_UI10,
        _INSERT_PANEL_UI10,
        _SELECT_PANEL_UI10,
    )),
    # Manage / Utilities / Automation: contents were not
    # captured in the inventory sources.  Best inventory
    # read, flagged for Neal's screenshots; every tool
    # here is a real command or says why not.
    ("Manage", (
        ("Settings", (
            ("Modern Display settings",
             "ModernDisplay_Settings", None),
            ("Key map", "ModernDisplay_KeyMap", None),
            ("Command palette",
             "ModernDisplay_CommandPalette", None),
            ("Preferences",
             _existing("", "Std_DlgPreferences"), None),
            ("Customize",
             _existing("", "Std_DlgCustomize"), None),
        )),
        ("Parameters", (
            ("Change Parameters", None,
             "A table of named values for the whole "
             "design is not available yet in the "
             "modern tools. Values can still be set "
             "in each tool panel."),
            ("Spreadsheet",
             _existing("SpreadsheetGui",
                       "Spreadsheet_CreateSheet"), None),
        )),
        ("History", (
            ("Versions", "Modern_Versions", None),
            ("Macros", "Modern_Macros", None),
        )),
        ("Inspect", (
            ("Assembly diagnostics",
             "Modern_AssemblyDiagnostics", None),
            ("Bill of materials",
             "Modern_AssemblyBom", None),
            ("Check Geometry",
             _existing("", "Part_CheckGeometry"), None),
        )),
    )),
    ("Utilities", (
        ("Make", (
            ("3D Print", None,
             "Sending a part to a printer is not "
             "available yet in the modern tools. "
             "Export Mesh on the Mesh tab writes a "
             "printable file."),
            ("Export", _existing("", "Std_Export"),
             None),
            ("Export Mesh",
             _existing("MeshGui", "Mesh_Export"), None),
        )),
        ("Check", (
            ("Measure", _existing("", "Std_Measure"),
             None),
            ("Interference",
             "Modern_AssemblyInterference", None),
            ("Check Geometry",
             _existing("", "Part_CheckGeometry"), None),
        )),
        ("Add-Ins", (
            ("Scripts and Add-Ins",
             _existing("", "Std_AddonMgr"), None),
            ("Macros", "Modern_Macros", None),
        )),
    )),
    ("Automation", (
        ("Automation", (
            ("Macros", "Modern_Macros", None),
            ("Record Macro",
             _existing("", "Std_DlgMacroRecord"), None),
            ("Run Macro",
             _existing("", "Std_DlgMacroExecute"), None),
            ("Command palette",
             "ModernDisplay_CommandPalette", None),
        )),
    )),
)


def remaining_tab_panels(tab_name):
    """UI-10 panels for a remaining tab, or ()."""
    for name, panels in REMAINING_TABS_UI10:
        if name == tab_name:
            return panels
    return ()


# ---------------------------------------------------------------------------
# Manage / Utilities / Automation corrected from the owner's
# own screenshots (2026-12-19): panel names and order are
# his; the screenshots do not show dropdown contents, so
# each panel's tool list below is ours.  Every tool those
# tabs carried before is kept under its best-fit panel
# (settings and workspace tools under Task Management,
# Versions under Release, the bill of materials and its
# spreadsheet under BOM, checking tools under Inspect,
# scripts and macros under Add-Ins); a panel purpose with
# no real command in this build (nesting, manufacturing
# notes on the model, writing an FBX file, system
# modelling) is disabled with a plain-words reason, never
# faked and never quietly swapped for a different tool.
# The unlabelled Utilities row is the row of checking
# icons in the screenshot (ruler, overlapping squares,
# rainbow sphere, green/red, grid, shapes, carbon badge):
# icon-only tools with tooltips, no panel name.  These
# panels are the remaining-tabs switch ON state for the
# three tabs; OFF restores their UI-10 panels above
# exactly.  The other remaining tabs are unchanged.
# ---------------------------------------------------------------------------

CORRECTED_TABS = (
    ("Manage", (
        ("Assign", (
            ("Assign Material",
             _existing("", "Std_SetMaterial"), None),
            ("Assign Appearance",
             _existing("", "Std_SetAppearance"), None),
        )),
        ("Release", (
            ("Versions", "Modern_Versions", None),
            ("Mark Released", None,
             "Marking a design as released for making is "
             "not available yet in the modern tools. "
             "Versions in this panel keeps earlier copies "
             "of the design."),
        )),
        ("BOM", (
            ("Bill of materials", "Modern_AssemblyBom",
             None),
            ("Spreadsheet",
             _existing("SpreadsheetGui",
                       "Spreadsheet_CreateSheet"), None),
        )),
        ("Process Management", (
            ("Change Parameters", None,
             "A table of named values for the whole "
             "design is not available yet in the "
             "modern tools. Values can still be set "
             "in each tool panel."),
            ("Assembly diagnostics",
             "Modern_AssemblyDiagnostics", None),
            ("Check Geometry",
             _existing("", "Part_CheckGeometry"), None),
            ("Macros", "Modern_Macros", None),
        )),
        ("Task Management", (
            ("Modern Display settings",
             "ModernDisplay_Settings", None),
            ("Key map", "ModernDisplay_KeyMap", None),
            ("Command palette",
             "ModernDisplay_CommandPalette", None),
            ("Preferences",
             _existing("", "Std_DlgPreferences"), None),
            ("Customize",
             _existing("", "Std_DlgCustomize"), None),
        )),
    )),
    ("Utilities", (
        ("Make", (
            ("3D Print", None,
             "Sending a part to a printer is not "
             "available yet in the modern tools. "
             "Export Mesh on the Mesh tab writes a "
             "printable file."),
            ("Export", _existing("", "Std_Export"), None),
            ("Export Mesh",
             _existing("MeshGui", "Mesh_Export"), None),
        )),
        ("Nest", (
            ("Nest Parts", None,
             "Arranging flat parts on a sheet to save "
             "material is not available yet in the "
             "modern tools."),
        )),
        ("Add-Ins", (
            ("Scripts and Add-Ins",
             _existing("", "Std_AddonMgr"), None),
            ("Macros", "Modern_Macros", None),
        )),
        ("Utility", (
            ("Command palette",
             "ModernDisplay_CommandPalette", None),
            ("Preferences",
             _existing("", "Std_DlgPreferences"), None),
        )),
        ("", (
            ("Measure", _existing("", "Std_Measure"),
             None),
            ("Interference",
             "Modern_AssemblyInterference", None),
            ("Curvature Map Analysis", None,
             _ANALYSIS_NOT_YET),
            ("Draft Analysis", None, _ANALYSIS_NOT_YET),
            ("Section Analysis",
             _existing("", "Std_ToggleClipPlane"), None),
            ("Center of Mass",
             _existing("", "Std_MassProperties"), None),
            ("Carbon Footprint", None,
             "Estimating the carbon footprint of a part "
             "is not available yet in the modern tools."),
        )),
        ("Inspect", (
            ("Measure", _existing("", "Std_Measure"),
             None),
            ("Interference",
             "Modern_AssemblyInterference", None),
            ("Check Geometry",
             _existing("", "Part_CheckGeometry"), None),
        )),
        ("Create PMI", (
            ("Create PMI", None,
             "Putting manufacturing notes and dimensions "
             "on the model itself is not available yet "
             "in the modern tools."),
            ("Annotation Label",
             _existing("", "Std_AnnotationLabel"), None),
        )),
        ("Select", (
            ("Selection Filters",
             _existing("", "Part_SelectFilter"), None),
            ("Selection Sets", None,
             "Saving a named set of selected things is "
             "not available yet in the modern tools."),
        )),
        ("Save to FBX File", (
            ("Save to FBX File", None,
             "Writing an FBX file is not available yet: "
             "this build has no FBX writer. Export in "
             "the Make panel writes other file types."),
        )),
    )),
    ("Automation", (
        ("Add-Ins", (
            ("Scripts and Add-Ins",
             _existing("", "Std_AddonMgr"), None),
            ("Macros", "Modern_Macros", None),
            ("Record Macro",
             _existing("", "Std_DlgMacroRecord"), None),
            ("Run Macro",
             _existing("", "Std_DlgMacroExecute"), None),
            ("Command palette",
             "ModernDisplay_CommandPalette", None),
        )),
        ("System Modeler", (
            ("Simulation", "Modern_AssemblySimulation",
             None),
            ("System Modeler", None,
             "Modelling a whole system of connected "
             "parts and how they behave together is not "
             "available yet in the modern tools. "
             "Simulation in this panel runs the assembly "
             "simulation."),
        )),
    )),
)


def corrected_tab_panels(tab_name):
    """Corrected panels for Manage / Utilities /
    Automation, or () for every other tab."""
    for name, panels in CORRECTED_TABS:
        if name == tab_name:
            return panels
    return ()


# Sketch is a contextual tab in the reference layout (UI-6):
# it appends after Automation while a sketch is in edit and
# hides again when the edit finishes.  Panel order is the
# reference order (clone plan UI-6 + inventory section 4):
# Create / Modify / Constraints / Dimensions / Configure /
# Inspect / Insert / Select / Finish Sketch.  Tools map to
# the existing sketch commands; constraint tools carry a
# "ModernChromeConstraint:<key>" pseudo-command that arms
# the same constraint mode the sketch palette arms, and
# Finish Sketch carries its own pseudo-command, because
# neither is a registered command.  Unbuilt tools are
# disabled with a plain-words reason, never faked.
SKETCH_TAB_NAME = "Sketch"
_FINISH_SKETCH_COMMAND = "ModernChromeFinishSketch"
_CONSTRAINT_COMMAND_PREFIX = "ModernChromeConstraint:"


def _constraint_command(key):
    return _CONSTRAINT_COMMAND_PREFIX + key


SKETCH_TAB_PANELS = (
    ("Create", (
        ("Line", "Modern_Line", None),
        ("Rectangle", "Modern_Rectangle", None),
        ("Circle", "Modern_Circle", None),
        ("Arc", "Modern_Arc", None),
        ("Polygon", "Modern_Polygon", None),
        ("Ellipse", "Modern_Ellipse", None),
        ("Slot", "Modern_Slot", None),
        ("Spline", "Modern_Spline", None),
        ("Conic Curve", None,
         "Conic curves are not available yet in the "
         "modern sketch tools."),
        ("Point", "Modern_Point", None),
        ("Text", "Modern_Text", None),
        ("Centreline", "Modern_SketchCentreline", None),
        ("Mirror", "Modern_SketchMirror", None),
        ("Circular Pattern", "Modern_SketchCircPattern",
         None),
        ("Rectangular Pattern", "Modern_SketchRectPattern",
         None),
        ("Project / Include", "Modern_SketchProject", None),
    )),
    ("Modify", (
        ("Fillet", "Modern_SketchFillet", None),
        ("Chamfer", "Modern_SketchChamfer", None),
        ("Trim", "Modern_Trim", None),
        ("Extend", "Modern_Extend", None),
        ("Break", "Modern_Break", None),
        ("Offset", "Modern_Offset", None),
        ("Sketch Scale", "Modern_SketchScale", None),
        ("Move", "Modern_SketchMove", None),
        ("Copy", "Modern_SketchCopy", None),
    )),
    ("Constraints", (
        ("Coincident", _constraint_command("coincident"),
         None),
        ("Parallel", _constraint_command("parallel"), None),
        ("Perpendicular",
         _constraint_command("perpendicular"), None),
        ("Horizontal/Vertical",
         _constraint_command("horver"), None),
        ("Equal", _constraint_command("equal"), None),
        ("Midpoint", _constraint_command("midpoint"), None),
        ("Symmetry", _constraint_command("symmetric"), None),
        ("Tangent", _constraint_command("tangent"), None),
        ("Concentric", _constraint_command("concentric"),
         None),
        ("Fix/UnFix", _constraint_command("fixed"), None),
        ("Collinear", _constraint_command("colinear"), None),
        ("Curvature", None,
         "Curvature is not available yet \u2014 sketches "
         "cannot hold a curvature constraint in this "
         "version."),
    )),
    ("Dimensions", (
        ("Dimension", "Modern_Dimension", None),
        ("Toggle Driving",
         "Modern_ToggleDimensionDriving", None),
        ("Clean Up Sketch", "Modern_SketchCleanup", None),
    )),
    _CONFIGURE_PANEL,
    ("Inspect", (
        ("Measure", None, _NOT_YET),
        ("Sketch Dimension", "Modern_Dimension", None),
    )),
    ("Insert", (
        ("Insert DXF", None,
         "Inserting a DXF file into a sketch is not "
         "available yet. Project / Include in the Create "
         "panel brings in existing geometry."),
        ("Insert SVG", None,
         "Inserting an SVG file into a sketch is not "
         "available yet."),
        ("Insert Image", None,
         "Inserting an image into a sketch is not "
         "available yet."),
    )),
    _SELECT_PANEL,
    ("Finish Sketch", (
        ("Finish Sketch", _FINISH_SKETCH_COMMAND, None),
    )),
)


def ribbon_tab_names():
    # The Sketch tab is contextual: its button exists in the
    # row but stays hidden until a sketch enters edit (UI-6).
    return tuple(name for name, _panels in RIBBON_TABS) \
        + (SKETCH_TAB_NAME,)


def ribbon_panels(tab_name):
    if tab_name == SKETCH_TAB_NAME:
        panels = SKETCH_TAB_PANELS
        if configurations_enabled():
            panels = tuple(
                _CONFIGURE_PANEL_REAL if name == "Configure"
                else (name, tools)
                for name, tools in panels)
        return panels
    panels = ()
    corrected = corrected_tab_panels(tab_name)
    if corrected:
        # Manage / Utilities / Automation follow the
        # owner's screenshots while the remaining-tabs
        # switch is on; off restores their UI-10 panels
        # exactly, tool for tool.
        panels = (corrected if remaining_tabs_enabled()
                  else remaining_tab_panels(tab_name))
    elif remaining_tabs_enabled():
        panels = remaining_tab_panels(tab_name)
    if not panels:
        for name, tab_panels in RIBBON_TABS:
            if name == tab_name:
                panels = tab_panels
                break
    if panels and assembly_chrome_enabled():
        # UI-11: the complete Assemble panel replaces the
        # earlier one on every tab that carries it; every
        # other panel is untouched.  Contact sets on
        # (its own switch, default ON) makes the last two
        # tools real; off is the UI-11 panel exactly.
        assemble_panel = (_ASSEMBLE_PANEL_CONTACT
                          if contact_sets_enabled()
                          else _ASSEMBLE_PANEL_UI11)
        panels = tuple(
            assemble_panel if name == "Assemble"
            else (name, tools)
            for name, tools in panels)
    if panels and configurations_enabled():
        # Configurations on (its own switch, default ON)
        # makes both Configure tools real on every tab
        # that carries the panel; off is the earlier
        # disabled panel exactly.
        panels = tuple(
            _CONFIGURE_PANEL_REAL if name == "Configure"
            else (name, tools)
            for name, tools in panels)
    return panels


def _sketch_in_edit():
    """The sketch currently in edit, or None.  Read directly
    from the Gui document, the same read the sketch palette
    poll makes, so the chrome needs no sketch-module import
    on its poll tick."""
    try:
        import FreeCADGui as Gui

        gui_doc = Gui.ActiveDocument
        in_edit = (gui_doc.getInEdit()
                   if gui_doc is not None else None)
        if in_edit is None:
            return None
        obj = getattr(in_edit, "Object", None)
        if obj is None or not obj.isDerivedFrom(
                "Sketcher::SketchObject"):
            return None
        return obj
    except Exception:
        return None


def chrome_enabled():
    """The D8 switch, default OFF: existing behaviour is
    untouched until the user turns the modern chrome on."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome")["param"], False))
    except Exception:
        return False


def set_chrome_enabled(enabled):
    """Persist the switch and apply/remove the chrome now."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome")["param"],
            bool(enabled))
    except Exception:
        pass
    if enabled:
        apply_chrome()
    else:
        remove_chrome()


def ribbon_sizing_enabled():
    """The UI-2 D8 switch, default ON: large/compact ribbon
    sizing with measured panel collapse.  OFF restores the
    UI-1 ribbon exactly."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_sizing")["param"],
            True))
    except Exception:
        return True


def set_ribbon_sizing_enabled(enabled):
    """Persist the sizing switch and rebuild the ribbon now
    if it exists."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_sizing")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_sizing()


def appbar_enabled():
    """The UI-3 D8 switch, default ON: the application bar
    above the ribbon.  OFF restores the UI-2 ribbon exactly
    (Settings and the view-cube placeholder back in the tab
    row, no bar)."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_appbar")["param"],
            True))
    except Exception:
        return True


def set_appbar_enabled(enabled):
    """Persist the application-bar switch and rebuild the
    top of the ribbon now if it exists."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_appbar")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_appbar()


def browser_tools_enabled():
    """The UI-4 D8 switch, default ON: browser eye toggles,
    settings and named-view nodes, context menu, active
    highlighting and drag reorder.  OFF restores the UI-3
    browser exactly."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_browser")["param"],
            True))
    except Exception:
        return True


def set_browser_tools_enabled(enabled):
    """Persist the browser switch and rebuild the browser
    now if it exists."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_browser")["param"],
            bool(enabled))
    except Exception:
        pass
    if _BROWSER is not None:
        _BROWSER.refresh(force=True)


def viewcube_enabled():
    """The UI-5 D8 switch, default ON: view cube and
    navigation bar over the canvas.  OFF restores the UI-4
    window exactly (placeholder label back, no cube or
    pill, canvas cube restored)."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_viewcube")["param"],
            True))
    except Exception:
        return True


def set_viewcube_enabled(enabled):
    """Persist the view-cube switch and apply it now."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_viewcube")["param"],
            bool(enabled))
    except Exception:
        pass
    refresh_viewcube_nav()


def sketch_tab_enabled():
    """The UI-6 D8 switch, default ON: the contextual Sketch
    tab in sketch edit, with the view cube flattened to the
    facing plane label.  OFF restores the UI-5 window
    exactly (no Sketch tab, cube stays a cube, the sketch
    palette is the sketch home)."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_sketch_tab")["param"],
            True))
    except Exception:
        return True


def set_sketch_tab_enabled(enabled):
    """Persist the Sketch-tab switch and apply it now."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_sketch_tab")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_sketch_tab(force_enter=bool(enabled))
    refresh_viewcube_nav()


def icons_enabled():
    """The UI-9 D8 switch, default ON: drawn-by-us tool
    icons on the ribbon, application bar and marking menu.
    OFF restores the UI-8 icons exactly."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_icons")["param"],
            True))
    except Exception:
        return True


def set_icons_enabled(enabled):
    """Persist the icons switch and redraw the ribbon and
    application bar now; the marking menu rebuilds itself
    each time it opens, so it follows on its own."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_icons")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_icons()


def remaining_tabs_enabled():
    """The UI-10 D8 switch, default ON: the remaining
    tabs (Surface, Mesh, Sheet Metal, Plastic, Manage,
    Utilities, Automation) carry their full tool lists,
    mapped to real commands where they exist and disabled
    with a plain-words reason where they do not.  OFF
    restores the UI-9 Surface / Mesh / Sheet Metal /
    Plastic tabs and the UI-10 Manage / Utilities /
    Automation panels exactly; ON gives those three tabs
    the panels from the owner's screenshots."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle(
                "modern_chrome_remaining_tabs")["param"],
            True))
    except Exception:
        return True


def set_remaining_tabs_enabled(enabled):
    """Persist the remaining-tabs switch and rebuild the
    current tab now, so the tools follow at once."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle(
                "modern_chrome_remaining_tabs")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_icons()


def assembly_chrome_enabled():
    """The UI-11 D8 switch, default ON: complete Assemble
    panel, assembly browser tree with Relationships and
    joint-origin eyes, active-component highlighting, and
    the grouped assembly timeline.  OFF restores the UI-10
    window exactly."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle(
                "modern_chrome_assembly")["param"],
            True))
    except Exception:
        return True


def set_assembly_chrome_enabled(enabled):
    """Persist the assembly-chrome switch and apply it now:
    rebuild the ribbon tab and the browser, and let the
    timeline strip re-read its mode on its next poll (and
    at once here, so the change is visible immediately)."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle(
                "modern_chrome_assembly")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_icons()
    if _BROWSER is not None:
        _BROWSER.refresh(force=True)
    try:
        import ModernDisplayTimeline as Timeline

        strip = Timeline.timeline_strip()
        if strip is not None:
            strip.refresh()
    except Exception:
        pass


def contact_sets_enabled():
    """The contact-sets D8 switch, default ON within
    chrome: Contact Sets opens the guided set panel and
    Enable Contact Sets flips the stored per-assembly
    flag.  OFF restores the UI-11 Assemble panel exactly
    and stops all enforcement (the assembly module reads
    the same parameter)."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle(
                "modern_chrome_contact_sets")["param"],
            True))
    except Exception:
        return True


def set_contact_sets_enabled(enabled):
    """Persist the contact-sets switch and rebuild the
    ribbon tab now, so the Assemble tools follow at
    once."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle(
                "modern_chrome_contact_sets")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_icons()


def configurations_enabled():
    """The configurations D8 switch, default ON within
    chrome: Configure Component and Configuration Table
    open the guided configuration table, and the browser
    marks the active configuration.  OFF restores the
    earlier disabled Configure tools exactly and stops
    switching (the configurations module reads the same
    parameter); stored tables are left untouched."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle(
                "modern_chrome_configurations")["param"],
            True))
    except Exception:
        return True


def set_configurations_enabled(enabled):
    """Persist the configurations switch and rebuild the
    ribbon tab and browser now, so the Configure tools
    and the active-configuration marker follow at once."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle(
                "modern_chrome_configurations")["param"],
            bool(enabled))
    except Exception:
        pass
    if _RIBBON is not None:
        _RIBBON.refresh_icons()
    if _BROWSER is not None:
        _BROWSER.refresh(force=True)


def timeline_chrome_enabled():
    """The UI-12 D8 switch, default ON: feature pictures,
    sketch grouping, the draggable end-of-design flag,
    step/play buttons and the fuller right-click menu on
    the timeline.  OFF restores the UI-11 timeline
    exactly."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle(
                "modern_chrome_timeline")["param"],
            True))
    except Exception:
        return True


def set_timeline_chrome_enabled(enabled):
    """Persist the timeline-chrome switch and redraw the
    timeline strip now, so the change is visible at
    once."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle(
                "modern_chrome_timeline")["param"],
            bool(enabled))
    except Exception:
        pass
    try:
        import ModernDisplayTimeline as Timeline

        strip = Timeline.timeline_strip()
        if strip is not None:
            strip.refresh()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Takeover / restore
# ---------------------------------------------------------------------------

_SNAPSHOT = None   # visibility snapshot while chrome is on
_RIBBON = None     # live ribbon widget wrapper
_BROWSER = None    # live browser widget wrapper
_NAV = None        # live view-cube/navigation overlay
_GUARD_TIMER = None

# Docks the guard never hides: ours, plus the sketch palette
# (it appears when a sketch enters edit and stays beside
# the UI-6 Sketch tab).
_GUARD_KEEP_DOCKS = _KEEP_VISIBLE_DOCKS + (
    "ModernSketchPaletteDock",
)


def _fit_chrome_to_window(mw):
    """Keep the chrome docks inside the window.

    The owner's hands-on window had the application bar's
    right cluster, the view cube and the timeline off the
    edges: the dock layout was wider and taller than the
    window, so right- and bottom-anchored pieces fell
    outside it.  Capping each chrome dock at the window
    size and re-docking a timeline that ended up floating
    or below the window keeps every piece reachable at
    1920 and at 1366 alike.  Caps come off again in
    remove_chrome, so chrome off restores the earlier
    window exactly."""
    if _SNAPSHOT is None or mw is None:
        return
    from PySide import QtCore, QtWidgets

    def dock(name):
        return mw.findChild(QtWidgets.QDockWidget, name)

    ribbon = dock(RIBBON_DOCK_OBJECT_NAME)
    if ribbon is not None:
        ribbon.setMaximumWidth(max(320, mw.width()))
        if ribbon.isVisible() and ribbon.width() > mw.width():
            mw.resizeDocks([ribbon], [mw.width()],
                           QtCore.Qt.Horizontal)
    browser = dock(BROWSER_DOCK_OBJECT_NAME)
    if browser is not None:
        browser.setMaximumWidth(
            max(240, mw.width() - 240))
        if browser.isVisible() \
                and browser.geometry().right() > mw.width():
            mw.resizeDocks(
                [browser],
                [max(240, mw.width() - 240)],
                QtCore.Qt.Horizontal)
    timeline = dock("ModernTimeline")
    if timeline is not None:
        timeline.setMaximumHeight(
            max(80, mw.height() - 200))
        if timeline.isFloating():
            timeline.setFloating(False)
            mw.addDockWidget(
                QtCore.Qt.BottomDockWidgetArea, timeline)
        if not timeline.isVisible():
            timeline.show()
            timeline.raise_()
        geo = timeline.geometry()
        if geo.top() >= mw.height() \
                or geo.bottom() > mw.height() \
                or geo.height() < 40:
            mw.resizeDocks(
                [timeline],
                [min(117, max(60, mw.height() // 4))],
                QtCore.Qt.Vertical)
            timeline.show()
            timeline.raise_()


def _guard_tick():
    """Re-hide stock chrome while applied.  The main window
    re-shows the Tasks dock on its own when the model dock
    and menus are hidden (measured), and workbench switches
    can revive toolbars; the guard is the final word.  The
    Tasks dock stays while a guided panel dialog is open --
    that is where panels live."""
    if _SNAPSHOT is None:
        return
    mw = _main_window()
    if mw is None:
        return
    from PySide import QtWidgets

    import FreeCADGui as Gui

    menu_bar = mw.menuBar()
    if menu_bar is not None and menu_bar.isVisible():
        menu_bar.hide()
    for bar in mw.findChildren(QtWidgets.QToolBar):
        if bar.isVisible():
            bar.hide()
    panel_open = False
    try:
        # activeDialog() returns False (not None) when no
        # dialog is open -- measured.
        panel_open = bool(Gui.Control.activeDialog())
    except Exception:
        panel_open = False
    if panel_open and sketch_tab_enabled() \
            and _sketch_in_edit() is not None:
        # UI-6: the sketch task dialog counts as an open
        # dialog, but its dock floats over the canvas and
        # the palette + Sketch tab replace it.  Only a real
        # guided panel keeps the Tasks dock in sketch edit.
        try:
            import ModernDisplayGuided as Guided

            panel_open = bool(Guided.guided_panel_open())
        except Exception:
            panel_open = False
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        name = dock.objectName()
        if name in _GUARD_KEEP_DOCKS:
            continue
        if name == "Tasks" and panel_open:
            continue
        if name == "ModernFormDock" \
                and panel_placement_enabled():
            # UI-8: the Form panel is a guided panel at the
            # right edge in the chrome; with placement off
            # the guard hides it exactly as before.
            continue
        if dock.isVisible():
            dock.hide()
    # UI-8: re-assert panel placement (a window resize makes
    # the overlay container recompute to its earlier
    # geometry -- measured -- so the guard is the backstop;
    # the panel base applies it immediately on open).
    refresh_panel_placement()
    _fit_chrome_to_window(mw)


def _start_guard(mw):
    global _GUARD_TIMER
    if _GUARD_TIMER is not None:
        return
    from PySide import QtCore

    _GUARD_TIMER = QtCore.QTimer(mw)
    _GUARD_TIMER.setInterval(500)
    _GUARD_TIMER.timeout.connect(_guard_tick)
    _GUARD_TIMER.start()


def _stop_guard():
    global _GUARD_TIMER
    if _GUARD_TIMER is not None:
        _GUARD_TIMER.stop()
        _GUARD_TIMER = None


def _main_window():
    try:
        import FreeCADGui as Gui
    except Exception:
        return None
    return Gui.getMainWindow()


def _visibility_snapshot(mw):
    from PySide import QtWidgets

    snap = {"menubar": None, "toolbars": {}, "docks": {}}
    menu_bar = mw.menuBar()
    if menu_bar is not None:
        snap["menubar"] = menu_bar.isVisible()
    for bar in mw.findChildren(QtWidgets.QToolBar):
        snap["toolbars"][bar.objectName()] = bar.isVisible()
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        snap["docks"][dock.objectName()] = dock.isVisible()
    return snap


def _show_sketch_palette_if_editing(mw):
    """The palette shows on sketch-session start only, so a
    chrome takeover/restore mid-edit (which hides it with
    the stock docks / restores its hidden snapshot) must
    put it back: it is the sketch home beside the Sketch
    tab, and the fallback when the chrome is off.  The
    stock sketch task dock follows the Sketch tab: hidden
    while it is up, back when the switch or chrome is off
    (the earlier sketch window exactly)."""
    if _sketch_in_edit() is None:
        return
    from PySide import QtWidgets

    dock = mw.findChild(QtWidgets.QDockWidget,
                        "ModernSketchPaletteDock")
    if dock is not None:
        dock.show()
    tasks = mw.findChild(QtWidgets.QDockWidget, "Tasks")
    if tasks is not None:
        panel_open = False
        try:
            import ModernDisplayGuided as Guided

            panel_open = bool(Guided.guided_panel_open())
        except Exception:
            panel_open = False
        tasks.setVisible(
            panel_open
            or not (chrome_is_applied()
                    and sketch_tab_enabled()))


def apply_chrome():
    """Show ribbon + browser + timeline; hide stock menus,
    toolbars and docks (snapshot first, for exact restore).
    Returns True when the chrome is up."""
    global _SNAPSHOT
    mw = _main_window()
    if mw is None:
        return False
    from PySide import QtCore, QtWidgets

    if _SNAPSHOT is None:
        _SNAPSHOT = _visibility_snapshot(mw)
    # Dock layout negotiation can grow the window past the
    # screen when the ribbon/browser docks first appear
    # (measured: 1920 -> 2218); the takeover keeps the
    # window size the user already had.
    keep_size = None
    if not mw.isMaximized() and not mw.isFullScreen():
        keep_size = mw.size()
    ribbon_dock = _ensure_ribbon_dock(mw)
    if _RIBBON is not None:
        _RIBBON.refresh_appbar()
    browser_dock = _ensure_browser_dock(mw)
    try:
        import ModernDisplayTimeline as Timeline

        Timeline.ensure_timeline_dock()
    except Exception:
        pass
    menu_bar = mw.menuBar()
    if menu_bar is not None:
        menu_bar.hide()
    for bar in mw.findChildren(QtWidgets.QToolBar):
        bar.hide()
    # Show ours first, hide stock last: showing a dock that is
    # tabified with a stock dock (browser with the model/tasks
    # docks on the left) can revive the tab group, so the hide
    # pass must be the final word.
    def _keep_dock(dock):
        if dock.objectName() in _KEEP_VISIBLE_DOCKS:
            return True
        # UI-8: an open Form panel stays up in the chrome
        # while panel placement is on (it moves to the
        # right edge below); placement off hides it with
        # the other panels, exactly as before.
        return (dock.objectName() == "ModernFormDock"
                and dock.isVisible()
                and panel_placement_enabled())

    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if _keep_dock(dock):
            dock.show()
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if not _keep_dock(dock):
            dock.hide()
    _show_sketch_palette_if_editing(mw)
    if ribbon_dock is not None:
        ribbon_dock.raise_()
    if browser_dock is not None:
        browser_dock.raise_()
    _start_guard(mw)
    if _RIBBON is not None:
        _RIBBON.refresh_sketch_tab()
    refresh_viewcube_nav()
    refresh_marking_menu()
    _fit_chrome_to_window(mw)
    # UI-8: a panel (or the Form panel) already open when
    # the chrome comes on moves to the right edge now.
    refresh_panel_placement()
    if keep_size is not None and mw.size() != keep_size:
        mw.resize(keep_size)
    if keep_size is not None:
        # The growth can also land after this returns, when
        # queued dock layout runs (measured); restore once
        # more on the next event-loop turns.
        def _restore_size(size=keep_size):
            if (not mw.isMaximized()
                    and not mw.isFullScreen()
                    and mw.size() != size):
                mw.resize(size)

        for delay in (0, 50, 250):
            QtCore.QTimer.singleShot(delay, _restore_size)
    return True


def remove_chrome():
    """Hide ribbon + browser and restore the exact visibility
    snapshot taken at takeover.  No snapshot (chrome never
    applied this session) means only our docks are hidden."""
    global _SNAPSHOT
    mw = _main_window()
    if mw is None:
        return False
    from PySide import QtWidgets

    _stop_guard()
    hide_marking_menu()
    # UI-8: chrome off with a panel open keeps the panel
    # open and returns it (and the Form panel) to its
    # earlier placement, title and button position before
    # the visibility snapshot is restored.
    restore_panel_placement()
    restore_form_placement()
    if _NAV is not None:
        _NAV.cube.hide()
        _NAV.pill.hide()
        _NAV.restore_canvas_cubes()
    for name in (RIBBON_DOCK_OBJECT_NAME,
                 BROWSER_DOCK_OBJECT_NAME,
                 "ModernTimeline"):
        dock = mw.findChild(QtWidgets.QDockWidget, name)
        if dock is not None:
            # Dock size caps are chrome-only; off restores
            # the earlier window exactly.
            dock.setMaximumWidth(16777215)
            dock.setMaximumHeight(16777215)
            if name != "ModernTimeline":
                dock.hide()
    snap = _SNAPSHOT
    _SNAPSHOT = None
    if _RIBBON is not None:
        # Chrome off in sketch edit: the Sketch tab goes away
        # and the earlier tab is restored for the next
        # takeover; the palette stays as the fallback.
        _RIBBON.refresh_sketch_tab()
    if snap is None:
        refresh_marking_menu()
        return True
    menu_bar = mw.menuBar()
    if menu_bar is not None and snap["menubar"] is not None:
        menu_bar.setVisible(bool(snap["menubar"]))
    for bar in mw.findChildren(QtWidgets.QToolBar):
        if bar.objectName() in snap["toolbars"]:
            bar.setVisible(bool(snap["toolbars"][bar.objectName()]))
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if dock.objectName() in snap["docks"]:
            dock.setVisible(bool(snap["docks"][dock.objectName()]))
    _show_sketch_palette_if_editing(mw)
    refresh_marking_menu()
    return True


def chrome_is_applied():
    return _SNAPSHOT is not None


def ensure_chrome():
    """Workbench-activation hook: apply only when the switch
    is on; off means do nothing at all."""
    if chrome_enabled():
        return apply_chrome()
    return False


# ---------------------------------------------------------------------------
# Ribbon widget
# ---------------------------------------------------------------------------

# Stock pixmap per constraint key for the Sketch tab buttons
# (the same set the sketch palette uses; Curvature has none
# and its button is disabled with the reason).
_CONSTRAINT_ICONS = {
    "horver": "Constraint_Horizontal",
    "coincident": "Constraint_PointOnPoint",
    "tangent": "Constraint_Tangent",
    "equal": "Constraint_EqualLength",
    "perpendicular": "Constraint_Perpendicular",
    "parallel": "Constraint_Parallel",
    "fixed": "Constraint_Block",
    "midpoint": "Constraint_Symmetric",
    "concentric": "Constraint_PointOnPoint",
    "colinear": "Constraint_Parallel",
    "symmetric": "Constraint_Symmetric",
}


def _tool_icon(command, label=None):
    """Icon for a ribbon tool.  UI-9 (switch on): the
    drawn-by-us icon for the tool's plain name, including
    tools with no command yet.  Switch off: the UI-8 icon
    exactly -- the registered command's icon, or the
    earlier constraint / finish icon for the UI-6
    pseudo-commands, and no icon for an unbuilt tool."""
    if label is not None and icons_enabled():
        try:
            import ModernDisplayIcons as Icons

            icon = Icons.drawn_icon(label)
            if icon is not None:
                return icon
        except Exception:
            pass
    if command is None:
        return None
    if command == _FINISH_SKETCH_COMMAND:
        # Drawn by us: green circle, white check (the stock
        # close-sketch pixmap resolves to a question mark in
        # this build -- measured in the UI-6 screenshot).
        try:
            from PySide import QtCore, QtGui

            image = QtGui.QPixmap(32, 32)
            image.fill(QtCore.Qt.transparent)
            painter = QtGui.QPainter(image)
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            painter.setBrush(QtGui.QColor(46, 125, 50))
            painter.setPen(QtCore.Qt.NoPen)
            painter.drawEllipse(2, 2, 28, 28)
            painter.setPen(QtGui.QPen(
                QtGui.QColor(255, 255, 255), 4,
                QtCore.Qt.SolidLine, QtCore.Qt.RoundCap,
                QtCore.Qt.RoundJoin))
            painter.drawPolyline(QtGui.QPolygonF([
                QtCore.QPointF(9, 17), QtCore.QPointF(14, 22),
                QtCore.QPointF(23, 10)]))
            painter.end()
            return QtGui.QIcon(image)
        except Exception:
            return None
    pixmap = None
    if command.startswith(_CONSTRAINT_COMMAND_PREFIX):
        pixmap = _CONSTRAINT_ICONS.get(
            command[len(_CONSTRAINT_COMMAND_PREFIX):])
    if pixmap:
        try:
            import FreeCADGui as Gui

            icon = Gui.getIcon(pixmap)
            if icon is not None and not icon.isNull():
                return icon
        except Exception:
            pass
        return None
    if command == _PRESS_PULL_COMMAND:
        # Icons switch off: the guided panel's own earlier
        # picture, like the Extrude tool beside it.
        command = "Modern_Extrude"
    if command.startswith(_EXISTING_COMMAND_PREFIX):
        # Icons switch off: the mapped command's own
        # earlier picture, where it has one.
        try:
            import FreeCADGui as Gui

            _module, real = _existing_parts(command)
            if _module:
                __import__(_module)
            info = Gui.Command.get(real).getInfo()
            pixmap = info.get("pixmap") or ""
            if pixmap:
                icon = Gui.getIcon(pixmap)
                if icon is not None and not icon.isNull():
                    return icon
        except Exception:
            pass
        return None
    import ModernDisplayCmd

    return ModernDisplayCmd.modern_command_icon(command)


def _existing_parts(command):
    """(module, real command) for a UI-10 mapped tool."""
    rest = command[len(_EXISTING_COMMAND_PREFIX):]
    module, _sep, real = rest.partition(":")
    return module, real


def _joint_like_kind(obj):
    """"joint" / "ground" / "rigid" for a relationship
    object, else None.  Discriminated by property presence,
    the same read the guided assembly panels make."""
    if obj is None:
        return None
    if hasattr(obj, "JointType") \
            and hasattr(obj, "Reference1"):
        return "joint"
    if hasattr(obj, "ObjectToGround"):
        return "ground"
    if hasattr(obj, "ObjectsToRigidGroup"):
        return "rigid"
    return None


def _assembly_joint_objects(assembly):
    """Relationship objects in an assembly's joints group,
    in group order (suppressed ones included)."""
    group = None
    for obj in getattr(assembly, "OutList", []) or []:
        if obj.TypeId == "Assembly::JointGroup":
            group = obj
            break
    if group is None:
        return []
    return [obj for obj in getattr(group, "Group", []) or []
            if _joint_like_kind(obj) is not None]


def _document_joint_objects(doc):
    out = []
    for obj in doc.Objects:
        if obj.TypeId == "Assembly::AssemblyObject":
            out.extend(_assembly_joint_objects(obj))
    return out


def toggle_joint_origins(doc=None, assembly=None):
    """Show every joint origin, or hide them all when every
    one is already shown.  Returns (shown, count); with no
    joints, (False, 0) and a plain-words status message.
    A joint origin is the joint's own view object, so the
    browser eye on a relationship and this tool agree."""
    doc = doc or App.ActiveDocument
    if doc is None:
        return (False, 0)
    joints = (_assembly_joint_objects(assembly)
              if assembly is not None
              else _document_joint_objects(doc))
    if not joints:
        try:
            mw = _main_window()
            if mw is not None and mw.statusBar() is not None:
                mw.statusBar().showMessage(
                    "No joints yet \u2014 make a joint first, "
                    "then its origin can be shown or hidden.",
                    8000)
        except Exception:
            pass
        return (False, 0)
    show = not all(_object_visible(joint) for joint in joints)
    for joint in joints:
        _set_object_visible(joint, show)
    if _BROWSER is not None:
        _BROWSER.refresh(force=True)
    return (show, len(joints))


def press_pull_availability():
    """(enabled, plain-words reason) for ribbon Press Pull.

    Greyed only when genuinely unavailable: no document, no
    solid or sketch to push or pull yet, a sketch in edit, or
    another guided panel open.  With a solid or sketch present
    and nothing selected the tool stays live -- the panel
    waits for a face or region pick, as Extrude does."""
    doc = App.ActiveDocument
    if doc is None:
        return (False,
                "Open or create a document with a solid or "
                "a sketch first, then Press Pull can push "
                "or pull a face or region.")
    if _sketch_in_edit() is not None:
        return (False,
                "Finish the sketch first, then Press Pull "
                "can push or pull a face or region.")
    try:
        import ModernDisplayPanelBase as _PanelBase

        if _PanelBase.guided_task_panel_open():
            return (False,
                    "Finish or cancel the open tool panel "
                    "first, then Press Pull can open.")
    except Exception:
        pass
    for obj in doc.Objects:
        if obj.TypeId == "PartDesign::Body" \
                or obj.isDerivedFrom(
                    "Sketcher::SketchObject"):
            return (True, "")
        if obj.isDerivedFrom("Part::Feature"):
            try:
                if obj.Shape is not None \
                        and obj.Shape.Volume > 0:
                    return (True, "")
            except Exception:
                pass
    return (False,
            "Make a solid or a sketch first, then Press "
            "Pull can push or pull a face or region.")


def _press_pull_preselection():
    """(object, subname) a Press Pull click should honour, or
    None: the first selected solid face, sketch region, or
    whole sketch, in selection order."""
    try:
        import FreeCADGui as Gui

        selection = Gui.Selection.getSelectionEx()
    except Exception:
        return None
    for entry in selection or ():
        obj = entry.Object
        subs = tuple(entry.SubElementNames or ())
        for sub in subs:
            if sub.startswith("Face") \
                    or sub.startswith("InternalFace"):
                return (obj, sub)
        if not subs and obj.isDerivedFrom(
                "Sketcher::SketchObject"):
            return (obj, "")
    return None


def run_press_pull(preselected=None):
    """Open Press Pull: the guided Extrude panel, titled
    Press Pull, with a preselected face or sketch region as
    its profile at once.  This is the one path the ribbon
    tool, the marking-menu slot and Repeat all take, so the
    three can never drift apart.  Join pulls the profile out
    of the solid; Reversed (or Cut) pushes it in -- the
    panel preview and volume readout show which, live.
    Returns True when the panel opened."""
    global _LAST_COMMAND
    enabled, reason = press_pull_availability()
    if not enabled:
        try:
            mw = _main_window()
            if mw is not None and mw.statusBar() is not None:
                mw.statusBar().showMessage(reason, 8000)
        except Exception:
            pass
        return False
    pick = preselected or _press_pull_preselection()
    import FreeCADGui as Gui

    Gui.runCommand("Modern_Extrude")
    try:
        import ModernDisplayPanelBase as _PanelBase

        panel = _PanelBase.get_active_panel()
    except Exception:
        panel = None
    if panel is None or getattr(panel, "_closed", True) \
            or getattr(panel, "_panel_kind", "") != "extrude":
        return False
    _LAST_COMMAND = (_PRESS_PULL_COMMAND, "Press Pull")
    # Title the panel for the tool the user clicked; the
    # panel itself (picking, preview, OK/Cancel) is the
    # guided Extrude panel unchanged.
    panel._command_name = "Press Pull"
    try:
        from PySide import QtWidgets

        for label in panel.form.findChildren(
                QtWidgets.QLabel):
            if label.text() == "<b>Modern Extrude</b>":
                label.setText("<b>Press Pull</b>")
                break
    except Exception:
        pass
    try:
        apply_panel_placement(panel)
    except Exception:
        pass
    if pick is not None:
        # The same canvas-pick path a click in the panel
        # takes, so profile state, preview and OK greying
        # all follow the panel's own rules.
        panel._on_canvas_pick(pick[0], pick[1])
    return True


def _run_ribbon_command(command):
    if command == _PRESS_PULL_COMMAND:
        run_press_pull()
        return
    if command == _AS_BUILT_JOINT_COMMAND:
        # The guided joint panel with As-built ticked: the
        # joint records where the parts already are.
        import ModernDisplayAssembly as Assembly

        Assembly.launch_joint_panel(as_built=True)
        return
    if command == _JOINT_ORIGINS_COMMAND:
        toggle_joint_origins()
        return
    if command == _FINISH_SKETCH_COMMAND:
        import ModernDisplaySketch as Sketch

        Sketch.finish_sketch()
        return
    if command.startswith(_CONSTRAINT_COMMAND_PREFIX):
        # Arm the same constraint mode the sketch palette
        # arms; clicking the armed constraint again disarms.
        key = command[len(_CONSTRAINT_COMMAND_PREFIX):]
        import ModernDisplaySketch as Sketch

        manager = Sketch.dimension_manager()
        if manager is None:
            return
        if (manager.constraint_tool_active()
                and manager.constraint_tool_key() == key):
            manager.cancel_constraint_tool()
        else:
            manager.start_constraint_tool(key)
        return
    import FreeCADGui as Gui

    if command.startswith(_EXISTING_COMMAND_PREFIX):
        # UI-10 mapped tool: load the module that
        # registers the real command, run it, then come
        # back to the modern workbench -- those commands
        # switch the active workbench themselves
        # (measured) and the chrome is home.  The
        # command's dialog stays open across the return
        # (measured).  Not recorded for Repeat: Repeat
        # runs modern tools, and this wrapper is what
        # makes the mapped tool safe to run here.
        module, real = _existing_parts(command)
        if module:
            __import__(module)
        Gui.runCommand(real)
        try:
            active = Gui.activeWorkbench()
            if active is None or active.name() != \
                    "ModernDisplayWorkbench":
                Gui.activateWorkbench(
                    "ModernDisplayWorkbench")
        except Exception:
            pass
        return
    note_command_run(command)
    Gui.runCommand(command)


class _Ribbon(object):
    """Tab row + per-tab panel row, reference order.

    UI-2 sizing (switch ``modern_chrome_sizing``, default
    ON): the first tool of each panel is large (icon over
    label), the rest of the visible tools are compact, the
    panel name with a chevron under the tools opens the
    full panel tool list, and panels are separated by
    vertical rules.  How many compact tools show is chosen
    from the measured ribbon width: the widest count whose
    computed panel widths fit, down to large-only, then
    caption-only panels -- so every panel stays visible
    with no sideways scrolling and no tool is unreachable
    (visible, or in its panel dropdown).  Sizing OFF is the
    UI-1 ribbon exactly: first four text buttons, a chevron
    button whose menu holds the remainder, a plain caption,
    and a sideways-scrolling panel row.
    """

    # Measured fixed sizes (px).  Panel width for a visible
    # count is computed from these plus the measured caption
    # text width, so the collapse thresholds follow the
    # real widgets instead of a guessed window width.
    LARGE_WIDTH = 76
    LARGE_HEIGHT = 72
    LARGE_ICON = 32
    COMPACT_WIDTH = 42
    COMPACT_HEIGHT = 72
    COMPACT_ICON = 22
    TOOL_SPACING = 2
    PANEL_MARGINS = 4      # 2 px each side inside a panel
    ROW_SPACING = 4        # between panels and rules
    RULE_WIDTH = 2
    CAPTION_PADDING = 18   # chevron + button padding
    # Measured floor: a one-tool panel (Mesh Export)
    # still lays out 110 px wide from its caption
    # button, wider than the computed tool width.
    PANEL_MIN_WIDTH = 110
    MAX_COMPACT = 12

    def __init__(self, parent):
        from PySide import QtCore, QtWidgets

        self.widget = QtWidgets.QWidget(parent)
        self.widget.setObjectName("ModernChromeRibbon")
        outer = QtWidgets.QVBoxLayout(self.widget)
        outer.setContentsMargins(4, 2, 4, 2)
        outer.setSpacing(2)

        tab_row = QtWidgets.QHBoxLayout()
        tab_row.setSpacing(2)
        self._tab_buttons = {}
        for name in ribbon_tab_names():
            button = QtWidgets.QPushButton(name, self.widget)
            button.setCheckable(True)
            button.setObjectName("ModernChromeTab_" + name)
            button.clicked.connect(
                lambda _checked=False, tab=name:
                    self.show_tab(tab))
            if name == SKETCH_TAB_NAME:
                # Contextual (UI-6): hidden until a sketch
                # enters edit; refresh_sketch_tab owns it.
                button.setToolTip(
                    "Sketch tools for the sketch being "
                    "edited.")
                button.hide()
            tab_row.addWidget(button)
            self._tab_buttons[name] = button
        tab_row.addStretch(1)
        self._tab_row = tab_row
        # Honest placeholder: the view cube / navigation bar
        # is a later piece; say so, disabled, in plain words.
        # With the application bar on (UI-3) this and Settings
        # live in the bar's right cluster and the tab row is
        # tabs only; with the bar off they return here, which
        # is the UI-2 tab row exactly.
        cube = QtWidgets.QPushButton(
            "View cube — not available yet", self.widget)
        cube.setObjectName("ModernChromeViewCube")
        # The stock stylesheet gives push buttons a wide
        # minimum; in the application bar that pushed Help
        # and Settings off the right edge in the owner's
        # hands-on test.  These two size to their text.
        cube.setMinimumWidth(0)
        cube.setStyleSheet("min-width: 0px;")
        cube.setEnabled(False)
        cube.setToolTip(
            "The view cube and navigation bar are not "
            "available yet. Orbit and zoom work as before.")
        self._cube_button = cube
        settings = QtWidgets.QPushButton("Settings", self.widget)
        settings.setObjectName("ModernChromeSettings")
        settings.setMinimumWidth(0)
        settings.setStyleSheet("min-width: 0px;")
        settings.setToolTip(
            "Modern Display settings, including the switch "
            "that turns this layout off.")
        settings.clicked.connect(self._open_settings)
        self._settings_button = settings
        self._build_appbar()
        outer.addWidget(self._appbar)
        outer.addLayout(tab_row)

        self._panel_host = QtWidgets.QWidget(self.widget)
        self._panel_row = QtWidgets.QHBoxLayout(self._panel_host)
        self._panel_row.setSpacing(6)
        self._panel_row.setContentsMargins(0, 0, 0, 0)
        scroll = QtWidgets.QScrollArea(self.widget)
        scroll.setObjectName("ModernChromeRibbonScroll")
        scroll.setWidget(self._panel_host)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            QtCore.Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(
            QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        # The panel row is wider than a laptop window by
        # design and scrolls; it must never set the ribbon's
        # minimum width, or the whole window layout grows
        # past the screen and the right-hand controls and
        # the timeline fall off the edges.
        scroll.setMinimumSize(0, 0)
        scroll.setSizePolicy(
            QtWidgets.QSizePolicy.Ignored,
            QtWidgets.QSizePolicy.Preferred)
        self._panel_host.setMinimumWidth(0)
        self.widget.setMinimumWidth(0)
        outer.addWidget(scroll)
        self._scroll = scroll
        # UI-1 defaults, restored exactly when sizing is off.
        self._scroll_policy = scroll.sizePolicy()
        self._host_policy = self._panel_host.sizePolicy()
        self._panel_widgets = []
        self._panel_info = []
        self._rule_widgets = []
        self._tool_buttons = {}
        self.current_tab = None
        self._pre_sketch_tab = None
        self._sketch_editing = False
        self.visible_compact = None
        self.panels_collapsed = False
        self._built_key = None
        self._building = False
        self._install_resize_watcher()
        self.show_tab("Solid")
        self.refresh_appbar()
        # UI-6: no stable signal for sketch-edit entry/exit,
        # so poll, the same pattern the sketch palette and
        # the application bar use.  Cheap in steady state:
        # one getInEdit read per tick.
        self._sketch_timer = QtCore.QTimer(self.widget)
        self._sketch_timer.setInterval(250)
        self._sketch_timer.timeout.connect(
            self.refresh_sketch_tab)
        self._sketch_timer.start()
        self.refresh_sketch_tab()

    # -- sizing choice ------------------------------------------------

    def _available_width(self):
        # Ribbon widget width minus the outer layout margins.
        # Before the dock is laid out the width is meaningless;
        # assume a wide window and let the resize watcher
        # correct the choice once real geometry arrives.
        width = self.widget.width()
        if width < 200:
            return 1920 - 8
        return width - 8

    def _caption_width(self, panel_name):
        from PySide import QtGui, QtWidgets

        metrics = QtGui.QFontMetrics(
            QtWidgets.QApplication.font())
        return metrics.horizontalAdvance(
            panel_name + " ▾") + self.CAPTION_PADDING

    def _panel_width(self, panel_name, tools, compact):
        """Computed panel width for ``compact`` visible
        compact tools (-1 = caption-only collapsed panel)."""
        caption = self._caption_width(panel_name)
        if compact < 0:
            return max(caption + self.PANEL_MARGINS,
                       self.PANEL_MIN_WIDTH)
        if not panel_name:
            # The unlabelled Utilities row: every tool is
            # a compact icon, no large first tool and no
            # panel name, as in the owner's screenshot.
            return (len(tools) * self.COMPACT_WIDTH
                    + max(0, len(tools) - 1)
                    * self.TOOL_SPACING
                    + self.PANEL_MARGINS)
        visible = min(len(tools), 1 + compact)
        tools_width = self.LARGE_WIDTH
        if visible > 1:
            tools_width += (visible - 1) * (
                self.COMPACT_WIDTH + self.TOOL_SPACING)
        return max(tools_width, caption,
                   self.PANEL_MIN_WIDTH - self.PANEL_MARGINS) \
            + self.PANEL_MARGINS

    def _row_width(self, panels, compact):
        total = sum(self._panel_width(name, tools, compact)
                    for name, tools in panels)
        if len(panels) > 1:
            total += (len(panels) - 1) * (
                self.RULE_WIDTH + 2 * self.ROW_SPACING)
        return total

    def choose_compact(self, tab_name, available=None):
        """Widest compact count whose panels fit the measured
        available width; -1 when even large-only panels do
        not fit and panels collapse to their captions."""
        panels = ribbon_panels(tab_name)
        if available is None:
            available = self._available_width()
        for compact in range(self.MAX_COMPACT, -2, -1):
            if self._row_width(panels, compact) <= available:
                return compact
        return -1

    def layout_metrics(self):
        """Measured layout numbers for gates and results."""
        return {
            "tab": self.current_tab,
            "sizing": ribbon_sizing_enabled(),
            "ribbon_width": self.widget.width(),
            "available_width": self._available_width(),
            "visible_compact": self.visible_compact,
            "panels_collapsed": self.panels_collapsed,
            "panel_widths": [p.width()
                             for p in self._panel_widgets],
            "row_width": (self._row_width(
                ribbon_panels(self.current_tab),
                self.visible_compact)
                if self.visible_compact is not None else None),
            "scroll_maximum":
                self._scroll.horizontalScrollBar().maximum(),
            "appbar": appbar_enabled(),
            "ribbon_min_width":
                self.widget.minimumSizeHint().width(),
            "tab_row_min_width":
                self._tab_row.minimumSize().width(),
            "appbar_min_width":
                self._appbar_layout.minimumSize().width(),
        }

    def _install_resize_watcher(self):
        from PySide import QtCore

        ribbon = self

        class _Watcher(QtCore.QObject):
            def eventFilter(self, _obj, event):
                if event.type() == QtCore.QEvent.Resize:
                    ribbon._on_resized()
                return False

        self._watcher = _Watcher(self.widget)
        self.widget.installEventFilter(self._watcher)

    def _on_resized(self):
        if self._building or self.current_tab is None:
            return
        if not ribbon_sizing_enabled():
            return
        compact = self.choose_compact(self.current_tab)
        if compact != self.visible_compact:
            self.show_tab(self.current_tab, force=True)

    def refresh_sizing(self):
        """Rebuild the current tab after the sizing switch
        flips, so the change is visible at once."""
        if self.current_tab is not None:
            self.show_tab(self.current_tab, force=True)

    def refresh_sketch_tab(self, force_enter=False):
        """UI-6 contextual Sketch tab state machine.

        Entering sketch edit (chrome on, switch on) appends
        the Sketch tab and makes it current, remembering the
        tab that was current.  The other tabs stay clickable
        while sketching and the poll never yanks the user
        back.  Leaving the edit (or switching the Sketch tab
        or the chrome off) hides the tab and, when Sketch is
        current, restores the remembered tab."""
        editing = bool(
            sketch_tab_enabled()
            and chrome_is_applied()
            and _sketch_in_edit() is not None)
        button = self._tab_buttons.get(SKETCH_TAB_NAME)
        if button is not None:
            button.setVisible(editing)
        if editing and not self._sketch_editing:
            if self.current_tab != SKETCH_TAB_NAME:
                self._pre_sketch_tab = self.current_tab
                self.show_tab(SKETCH_TAB_NAME)
        elif editing and force_enter:
            if self.current_tab != SKETCH_TAB_NAME:
                self._pre_sketch_tab = self.current_tab
                self.show_tab(SKETCH_TAB_NAME)
        elif not editing and self._sketch_editing:
            if self.current_tab == SKETCH_TAB_NAME:
                self.show_tab(self._pre_sketch_tab or "Solid")
            self._pre_sketch_tab = None
        self._sketch_editing = editing
        mw = _main_window()
        if mw is not None:
            _show_sketch_palette_if_editing(mw)
        if editing and self.current_tab == SKETCH_TAB_NAME:
            self._sync_constraint_buttons()

    def _sync_constraint_buttons(self):
        """Check the armed constraint's ribbon button, the
        same state the sketch palette shows.  Never creates
        the manager just to read it."""
        try:
            import ModernDisplaySketch as Sketch

            manager = getattr(Sketch, "_DIMENSION_MANAGER",
                              None)
            armed = (manager.constraint_tool_key()
                     if manager is not None
                     and manager.constraint_tool_active()
                     else None)
        except Exception:
            armed = None
        for info in self._panel_info:
            if info["name"] != "Constraints":
                continue
            for (label, command, _reason), action in zip(
                    info["all_tools"],
                    info["dropdown_actions"]):
                if command and command.startswith(
                        _CONSTRAINT_COMMAND_PREFIX):
                    key = command[
                        len(_CONSTRAINT_COMMAND_PREFIX):]
                    action.setCheckable(True)
                    action.setChecked(key == armed)
            for (label, command, _reason), button in zip(
                    info["visible_tools"], info["buttons"]):
                if command and command.startswith(
                        _CONSTRAINT_COMMAND_PREFIX):
                    key = command[
                        len(_CONSTRAINT_COMMAND_PREFIX):]
                    button.setCheckable(True)
                    button.setChecked(key == armed)


    # -- application bar (UI-3) ---------------------------------------
    #
    # Thin strip above the tab row: data panel and home
    # (disabled with a reason -- no local equivalent yet),
    # file menu, save, undo, redo and the workspace label on
    # the left; open-document tabs and a new-document button
    # in the centre; view-cube placeholder, help and Settings
    # on the right.  The reference right cluster also has
    # assistant, extensions, job status, notifications and a
    # profile menu: those have no local equivalent and are
    # omitted rather than faked (R-12); help and Settings are
    # the real local needs in that cluster.

    # (label, standard command, tooltip) in menu order.
    FILE_MENU_ITEMS = (
        ("New", "Std_New", "Start a new document."),
        ("Open...", "Std_Open", "Open a document from a file."),
        ("Save", "Std_Save", "Save the current document."),
        ("Save As...", "Std_SaveAs",
         "Save the current document under a new name."),
        ("Export...", "Std_Export",
         "Export the selected items to a file."),
    )
    # Workspace switcher order; only Design exists here.
    WORKSPACES = (
        "Design", "Generative Design", "Render", "Animation",
        "Simulation", "Manufacture", "Drawing", "Electronics",
    )

    def _build_appbar(self):
        from PySide import QtCore, QtWidgets

        bar = QtWidgets.QWidget(self.widget)
        bar.setObjectName("ModernChromeAppBar")
        bar.setMinimumWidth(0)
        layout = QtWidgets.QHBoxLayout(bar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        self._appbar = bar
        self._appbar_layout = layout
        self._appbar_on = None

        def button(text, name, tooltip, enabled=True):
            # Tool buttons, not push buttons: the stock
            # stylesheet gives every push button a wide
            # minimum (measured 106 px), which would make
            # the bar wider than the tab row it replaces.
            widget = QtWidgets.QToolButton(bar)
            widget.setText(text)
            widget.setMinimumWidth(0)
            widget.setObjectName(name)
            widget.setToolTip(tooltip)
            widget.setEnabled(enabled)
            layout.addWidget(widget)
            return widget

        self._data_panel_button = button(
            "Data panel", "ModernChromeDataPanel",
            "The data panel is not available yet. Use File, "
            "then Open, to open a file.", enabled=False)
        file_button = button(
            "File \u25be", "ModernChromeFileMenu",
            "New, open, save and export documents.")
        file_menu = QtWidgets.QMenu(bar)
        file_menu.setObjectName("ModernChromeFileMenuList")
        file_menu.setToolTipsVisible(True)
        self._file_actions = {}
        for label, command, tooltip in self.FILE_MENU_ITEMS:
            action = file_menu.addAction(label)
            action.setObjectName(
                "ModernChromeFile_" + label.replace("...", "")
                .replace(" ", ""))
            action.setToolTip(tooltip)
            action.triggered.connect(
                lambda _checked=False, cmd=command:
                    self._run_stock(cmd))
            self._file_actions[label] = action
        file_menu.aboutToShow.connect(self._refresh_appbar_state)
        file_button.clicked.connect(
            lambda _checked=False, m=file_menu, b=file_button:
                m.popup(b.mapToGlobal(
                    QtCore.QPoint(0, b.height()))))
        self._file_menu = file_menu
        self._save_button = button(
            "Save", "ModernChromeSave",
            "Save the current document.")
        self._save_button.clicked.connect(
            lambda _checked=False: self._run_stock("Std_Save"))
        self._undo_button = button(
            "Undo", "ModernChromeUndo", "Undo the last change.")
        self._undo_button.clicked.connect(
            lambda _checked=False: self._run_stock("Std_Undo"))
        self._redo_button = button(
            "Redo", "ModernChromeRedo",
            "Redo the change you just undid.")
        self._redo_button.clicked.connect(
            lambda _checked=False: self._run_stock("Std_Redo"))
        self._home_button = button(
            "Home", "ModernChromeHome",
            "Home is not available yet. Your open documents "
            "are in the tabs here.", enabled=False)
        workspace_button = button(
            "DESIGN \u25be", "ModernChromeWorkspace",
            "Workspace: Design, where the modelling tabs live.")
        workspace_menu = QtWidgets.QMenu(bar)
        workspace_menu.setObjectName("ModernChromeWorkspaceMenu")
        workspace_menu.setToolTipsVisible(True)
        self._workspace_actions = {}
        for name in self.WORKSPACES:
            action = workspace_menu.addAction(name)
            action.setObjectName(
                "ModernChromeWorkspace_" + name.replace(" ", ""))
            if name == "Design":
                action.setCheckable(True)
                action.setChecked(True)
                action.setToolTip(
                    "The Design workspace, where the "
                    "modelling tabs live.")
            else:
                action.setEnabled(False)
                action.setToolTip(
                    "Only the Design workspace is available "
                    "yet.")
            self._workspace_actions[name] = action
        workspace_button.clicked.connect(
            lambda _checked=False, m=workspace_menu,
            b=workspace_button:
                m.popup(b.mapToGlobal(
                    QtCore.QPoint(0, b.height()))))
        self._workspace_menu = workspace_menu

        # Centre: open-document tabs.  The scroll area is
        # width-ignored so many documents never widen the
        # window minimum; tabs scroll sideways instead.
        self._doc_host = QtWidgets.QWidget(bar)
        self._doc_row = QtWidgets.QHBoxLayout(self._doc_host)
        self._doc_row.setContentsMargins(0, 0, 0, 0)
        self._doc_row.setSpacing(2)
        scroll = QtWidgets.QScrollArea(bar)
        scroll.setObjectName("ModernChromeDocTabs")
        scroll.setWidget(self._doc_host)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(
            QtCore.Qt.ScrollBarAsNeeded)
        scroll.setVerticalScrollBarPolicy(
            QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setSizePolicy(QtWidgets.QSizePolicy.Ignored,
                             QtWidgets.QSizePolicy.Preferred)
        scroll.setMinimumWidth(0)
        # The scroll area's height hint is far taller than
        # the bar (measured 64 px); the bar is a thin strip.
        scroll.setFixedHeight(34)
        layout.addWidget(scroll, 1)
        self._doc_scroll = scroll
        self._doc_tab_buttons = {}
        self._doc_close_buttons = {}
        self._doc_signature = None
        # The new-document "+" button is built with the
        # document tabs, right after the last tab.
        self._new_button = None

        # Right cluster: view-cube placeholder and Settings
        # move in here while the bar is on (see
        # refresh_appbar); help is the real standard command.
        right = QtWidgets.QHBoxLayout()
        right.setSpacing(2)
        help_button = QtWidgets.QToolButton(bar)
        help_button.setText("Help")
        help_button.setMinimumWidth(0)
        help_button.setObjectName("ModernChromeHelp")
        help_button.setToolTip(
            "Open the help pages in your browser.")
        help_button.clicked.connect(
            lambda _checked=False:
                self._run_stock("Std_OnlineHelp"))
        right.addWidget(help_button)
        self._help_button = help_button
        layout.addLayout(right)
        self._appbar_right = right

        # Keep document tabs and undo/redo honest as the
        # model changes under us (same pattern as the
        # browser tree refresh).
        self._file_button = file_button
        self._workspace_button = workspace_button
        self._appbar_timer = QtCore.QTimer(self.widget)
        self._appbar_timer.setInterval(500)
        self._appbar_timer.timeout.connect(
            self._refresh_appbar_state)
        self._appbar_timer.start()
        self._apply_appbar_icons()

    # Application-bar icon names by button (UI-9).  The
    # Settings button lives in the tab row while the bar is
    # off, so it carries its icon either way; every other
    # button is in the bar.  Switch off clears every icon
    # and restores the text-only UI-8 bar exactly.
    def _appbar_icon_buttons(self):
        return (
            ("Data panel", self._data_panel_button),
            ("File", self._file_button),
            ("Save", self._save_button),
            ("Undo", self._undo_button),
            ("Redo", self._redo_button),
            ("Home", self._home_button),
            ("Workspace", self._workspace_button),
            ("Help", self._help_button),
            ("Settings", self._settings_button),
        )

    def _apply_appbar_icons(self):
        from PySide import QtCore, QtGui, QtWidgets

        on = icons_enabled()
        for name, widget in self._appbar_icon_buttons():
            icon = _tool_icon(None, name) if on else None
            if icon is not None:
                widget.setIcon(icon)
                widget.setIconSize(QtCore.QSize(16, 16))
                if isinstance(widget, QtWidgets.QToolButton):
                    widget.setToolButtonStyle(
                        QtCore.Qt.ToolButtonTextBesideIcon)
            else:
                widget.setIcon(QtGui.QIcon())
                if isinstance(widget, QtWidgets.QToolButton):
                    widget.setToolButtonStyle(
                        QtCore.Qt.ToolButtonTextOnly)
        for label, action in self._file_actions.items():
            icon = (_tool_icon(None, label.replace("...", ""))
                    if on else None)
            action.setIcon(icon if icon is not None
                           else QtGui.QIcon())
        design = self._workspace_actions.get("Design")
        if design is not None:
            icon = _tool_icon(None, "Workspace") if on else None
            design.setIcon(icon if icon is not None
                           else QtGui.QIcon())
        # Document tabs carry the cube while icons are on;
        # rebuild them so the change shows at once.
        self._doc_signature = None
        self._refresh_appbar_state()

    def refresh_icons(self):
        """UI-9 switch flip: rebuild the ribbon panels and
        the application bar so every icon follows at once."""
        if self.current_tab is not None:
            self.show_tab(self.current_tab, force=True)
        self._apply_appbar_icons()

    def refresh_appbar(self):
        """Apply the application-bar switch: bar on moves
        Settings and the view-cube placeholder into the bar
        (tab row is tabs only); bar off hides the bar and
        returns them to the tab row (UI-2 exactly)."""
        on = appbar_enabled()
        if on != self._appbar_on:
            if on:
                self._tab_row.removeWidget(self._cube_button)
                self._tab_row.removeWidget(
                    self._settings_button)
                self._appbar_right.insertWidget(
                    0, self._cube_button)
                self._appbar_right.addWidget(
                    self._settings_button)
                self._appbar.show()
            else:
                self._appbar_right.removeWidget(
                    self._cube_button)
                self._appbar_right.removeWidget(
                    self._settings_button)
                self._tab_row.addWidget(self._cube_button)
                self._tab_row.addWidget(self._settings_button)
                self._appbar.hide()
            self.refresh_viewcube_placeholder()
            self._settings_button.show()
            self._appbar_on = on
            self.widget.updateGeometry()
        self._refresh_appbar_state()

    def refresh_viewcube_placeholder(self):
        """The honest placeholder label shows only while
        the real view cube is switched off (UI-4 exactly);
        with the cube on, the label is gone."""
        self._cube_button.setVisible(not viewcube_enabled())

    def _run_stock(self, command):
        import FreeCADGui as Gui

        note_command_run(command)
        Gui.runCommand(command)
        self._refresh_appbar_state()

    @staticmethod
    def _document_modified(name):
        """Unsaved-changes state: the Gui document's Modified
        flag (the App touched flag is recompute state, not
        unsaved state -- measured)."""
        try:
            import FreeCADGui as Gui

            return bool(Gui.getDocument(name).Modified)
        except Exception:
            return False

    def _appbar_signature(self):
        active = (App.ActiveDocument.Name
                  if App.ActiveDocument is not None else None)
        docs = []
        for name in App.listDocuments():
            try:
                label = App.getDocument(name).Label or name
            except Exception:
                label = name
            docs.append((name, label,
                         self._document_modified(name)))
        return (tuple(docs), active)

    def _refresh_appbar_state(self):
        if not hasattr(self, "_doc_row"):
            return
        signature = self._appbar_signature()
        if signature != self._doc_signature:
            self._doc_signature = signature
            self._rebuild_doc_tabs(signature)
        active = App.ActiveDocument
        has_doc = active is not None
        self._save_button.setEnabled(has_doc)
        for label in ("Save", "Save As...", "Export..."):
            self._file_actions[label].setEnabled(has_doc)
        undo = redo = 0
        if has_doc:
            try:
                undo = int(active.UndoCount)
                redo = int(active.RedoCount)
            except Exception:
                undo = redo = 0
        self._undo_button.setEnabled(undo > 0)
        self._redo_button.setEnabled(redo > 0)
        self._sync_press_pull_state()

    def _sync_press_pull_state(self):
        """Press Pull greys only when genuinely unavailable
        (press_pull_availability), with the plain-words
        reason as its tooltip; otherwise it is live with
        what it does.  Synced on tab build and on the
        application-bar poll, so creating the first solid,
        entering a sketch or opening a panel follows at
        once.  Buttons and panel-dropdown actions agree."""
        if not getattr(self, "_panel_info", None):
            return
        enabled, reason = press_pull_availability()
        tooltip = (_PRESS_PULL_TOOLTIP if enabled
                   else "Press Pull. " + reason)
        for info in self._panel_info:
            for (label, command, _reason), button in zip(
                    info["visible_tools"], info["buttons"]):
                if command == _PRESS_PULL_COMMAND:
                    button.setEnabled(enabled)
                    button.setToolTip(tooltip)
            for (label, command, _reason), action in zip(
                    info["all_tools"],
                    info["dropdown_actions"]):
                if command == _PRESS_PULL_COMMAND:
                    action.setEnabled(enabled)
                    action.setToolTip(tooltip)

    def _rebuild_doc_tabs(self, signature):
        from PySide import QtCore, QtWidgets

        docs, active = signature
        while self._doc_row.count():
            item = self._doc_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._doc_tab_buttons = {}
        self._doc_close_buttons = {}
        for name, label, modified in docs:
            tab = QtWidgets.QToolButton(self._doc_host)
            tab.setText(label + ("*" if modified else ""))
            tab.setMinimumWidth(0)
            tab.setObjectName("ModernChromeDocTab_" + name)
            tab.setCheckable(True)
            tab.setChecked(name == active)
            tab.setToolTip(
                label + (" \u2014 unsaved changes"
                         if modified else ""))
            if icons_enabled():
                icon = _tool_icon(None, "Document")
                if icon is not None:
                    tab.setIcon(icon)
                    tab.setIconSize(QtCore.QSize(16, 16))
                    tab.setToolButtonStyle(
                        QtCore.Qt.ToolButtonTextBesideIcon)
            tab.clicked.connect(
                lambda _checked=False, doc=name:
                    self._activate_document(doc))
            self._doc_row.addWidget(tab)
            self._doc_tab_buttons[name] = tab
            close = QtWidgets.QToolButton(self._doc_host)
            close.setText("\u00d7")
            close.setMinimumWidth(0)
            close.setObjectName("ModernChromeDocClose_" + name)
            close.setToolTip("Close " + label)
            close.clicked.connect(
                lambda _checked=False, doc=name:
                    self._close_document(doc))
            self._doc_row.addWidget(close)
            self._doc_close_buttons[name] = close
        new_button = QtWidgets.QToolButton(self._doc_host)
        new_button.setText("+")
        new_button.setMinimumWidth(0)
        new_button.setObjectName("ModernChromeNewDocument")
        new_button.setToolTip("New document")
        if icons_enabled():
            icon = _tool_icon(None, "New document")
            if icon is not None:
                new_button.setIcon(icon)
                new_button.setIconSize(QtCore.QSize(16, 16))
                new_button.setToolButtonStyle(
                    QtCore.Qt.ToolButtonTextBesideIcon)
        new_button.clicked.connect(
            lambda _checked=False: self._run_stock("Std_New"))
        self._doc_row.addWidget(new_button)
        self._new_button = new_button
        self._doc_row.addStretch(1)

    def _activate_document(self, name):
        try:
            import FreeCADGui as Gui

            Gui.setActiveDocument(name)
        except Exception:
            pass
        self._refresh_appbar_state()

    def _close_document(self, name):
        """Close through the save prompt: unsaved documents
        ask Save / Discard / Cancel first, exactly the choice
        the standard window offers; a cancelled save keeps
        the document open."""
        try:
            doc = App.getDocument(name)
        except Exception:
            return
        if self._document_modified(name):
            from PySide import QtWidgets

            box = QtWidgets.QMessageBox(self.widget)
            box.setObjectName("ModernChromeClosePrompt")
            box.setIcon(QtWidgets.QMessageBox.Question)
            box.setWindowTitle("Unsaved Document")
            box.setText(
                "Save all changes to document '%s' before "
                "closing?" % (doc.Label or name))
            box.setInformativeText(
                "Otherwise, all changes will be lost.")
            box.setStandardButtons(
                QtWidgets.QMessageBox.Discard
                | QtWidgets.QMessageBox.Cancel
                | QtWidgets.QMessageBox.Save)
            box.setDefaultButton(QtWidgets.QMessageBox.Save)
            box.setEscapeButton(QtWidgets.QMessageBox.Cancel)
            answer = box.exec()
            box.deleteLater()
            if answer == QtWidgets.QMessageBox.Cancel:
                return
            if answer == QtWidgets.QMessageBox.Save:
                self._activate_document(name)
                self._run_stock("Std_Save")
                if self._document_modified(name):
                    # Save was cancelled in its own dialog.
                    return
        App.closeDocument(name)
        self._refresh_appbar_state()

    def _open_settings(self):
        # The one Settings home lives in the task strip popup;
        # show that popup at the ribbon Settings button without
        # unhiding the strip dock.
        mw = _main_window()
        if mw is None:
            return
        from PySide import QtCore, QtWidgets

        menu = mw.findChild(QtWidgets.QMenu,
                            "ModernStrip_SettingsMenu")
        button = self.widget.findChild(
            QtWidgets.QPushButton, "ModernChromeSettings")
        if menu is None or button is None:
            return
        menu.popup(button.mapToGlobal(
            QtCore.QPoint(0, button.height())))

    # -- panel row build ----------------------------------------------

    def show_tab(self, tab_name, force=False):
        from PySide import QtCore, QtWidgets

        sizing = ribbon_sizing_enabled()
        compact = (self.choose_compact(tab_name)
                   if sizing else None)
        key = (tab_name, sizing, compact)
        if not force and key == self._built_key:
            for name, button in self._tab_buttons.items():
                button.setChecked(name == tab_name)
            self.current_tab = tab_name
            return
        self._building = True
        try:
            for name, button in self._tab_buttons.items():
                button.setChecked(name == tab_name)
            while self._panel_row.count():
                item = self._panel_row.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.setParent(None)
                    widget.deleteLater()
            self._panel_widgets = []
            self._panel_info = []
            self._rule_widgets = []
            self._tool_buttons = {}
            self.visible_compact = compact
            self.panels_collapsed = bool(
                sizing and compact is not None and compact < 0)
            if sizing:
                self._panel_row.setSpacing(self.ROW_SPACING)
                self._scroll.setHorizontalScrollBarPolicy(
                    QtCore.Qt.ScrollBarAlwaysOff)
                self._scroll.setSizePolicy(
                    QtWidgets.QSizePolicy.Ignored,
                    QtWidgets.QSizePolicy.Preferred)
                self._scroll.setMinimumWidth(0)
                self._panel_host.setSizePolicy(
                    QtWidgets.QSizePolicy.Ignored,
                    QtWidgets.QSizePolicy.Preferred)
                self._panel_host.setMinimumWidth(0)
            else:
                # UI-1 exactly: scrolling row, default sizing.
                self._panel_row.setSpacing(6)
                self._scroll.setHorizontalScrollBarPolicy(
                    QtCore.Qt.ScrollBarAsNeeded)
                self._scroll.setSizePolicy(self._scroll_policy)
                self._panel_host.setSizePolicy(self._host_policy)
            panels = ribbon_panels(tab_name)
            for index, (panel_name, tools) in enumerate(panels):
                if sizing and index:
                    rule = QtWidgets.QFrame(self._panel_host)
                    rule.setObjectName(
                        "ModernChromePanelRule_" + panel_name)
                    rule.setFrameShape(QtWidgets.QFrame.VLine)
                    rule.setFrameShadow(QtWidgets.QFrame.Sunken)
                    rule.setFixedWidth(self.RULE_WIDTH)
                    self._panel_row.addWidget(rule)
                    self._rule_widgets.append(rule)
                if sizing:
                    info = self._build_sized_panel(
                        panel_name, tools, compact)
                else:
                    info = self._build_ui1_panel(
                        panel_name, tools)
                self._panel_row.addWidget(info["widget"])
                self._panel_widgets.append(info["widget"])
                self._panel_info.append(info)
            self._panel_row.addStretch(1)
            self.current_tab = tab_name
            self._built_key = key
            self._sync_press_pull_state()
        finally:
            self._building = False

    def _tool_action(self, menu, panel_name, label, command,
                     reason):
        action = menu.addAction(label)
        action.setObjectName(
            "ModernChromeDropdownTool_%s_%s"
            % (panel_name, label))
        icon = _tool_icon(command, label)
        if icon is not None:
            action.setIcon(icon)
        if command is None:
            action.setEnabled(False)
            action.setToolTip(
                "%s. %s" % (label, reason or _NOT_YET))
        else:
            action.setToolTip(label)
            action.triggered.connect(
                lambda _checked=False, cmd=command:
                    _run_ribbon_command(cmd))
        return action

    @staticmethod
    def _wrap_label(label, max_chars):
        """Wrap a tool name over lines for a narrow button
        instead of letting the button shorten it with dots.
        The full name stays in the tooltip either way."""
        lines = []
        current = ""
        for word in label.split():
            while len(word) > max_chars:
                if current:
                    lines.append(current)
                    current = ""
                lines.append(word[:max_chars])
                word = word[max_chars:]
            if current and len(current) + 1 + len(word) \
                    > max_chars:
                lines.append(current)
                current = word
            elif current:
                current = current + " " + word
            else:
                current = word
        if current:
            lines.append(current)
        return "\n".join(lines)

    def _build_sized_panel(self, panel_name, tools, compact):
        """UI-2 panel: large first tool, compact rest, panel
        name + chevron opening the full tool list."""
        from PySide import QtCore, QtWidgets

        panel = QtWidgets.QWidget(self._panel_host)
        panel.setObjectName("ModernChromePanel_" + panel_name)
        panel.setSizePolicy(QtWidgets.QSizePolicy.Fixed,
                            QtWidgets.QSizePolicy.Preferred)
        layout = QtWidgets.QVBoxLayout(panel)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.setSpacing(1)
        tools_row = QtWidgets.QHBoxLayout()
        tools_row.setSpacing(self.TOOL_SPACING)
        if not panel_name and compact >= 0:
            # Unlabelled icon row: all tools show as
            # compact icons; the chevron caption below
            # still opens the full list with names.
            visible_tools = tools
        else:
            visible_tools = (tools[:1 + compact]
                             if compact >= 0 else ())
        buttons = []
        for position, (label, command, reason) in enumerate(
                visible_tools):
            large = position == 0 and bool(panel_name)
            button = QtWidgets.QToolButton(panel)
            button.setObjectName("ModernChromeTool_" + label)
            button.setAccessibleName(label)
            icon = _tool_icon(command, label)
            if large:
                button.setFixedSize(self.LARGE_WIDTH,
                                    self.LARGE_HEIGHT)
                button.setIconSize(QtCore.QSize(
                    self.LARGE_ICON, self.LARGE_ICON))
                button.setToolButtonStyle(
                    QtCore.Qt.ToolButtonTextUnderIcon)
                wrapped = self._wrap_label(label, 12)
                button.setText(wrapped)
                font = button.font()
                # UI-10: a long large-tool name (Create
                # Mesh Section Sketch, Export Mesh, Modern
                # Display settings) elided at 9 pt in the
                # fixed large button -- measured in the
                # UI-10 screenshots.  Long names set
                # smaller so every word shows; short names
                # are unchanged.
                lines = wrapped.split("\n")
                if len(lines) > 2:
                    button.setIconSize(QtCore.QSize(
                        24, 24))
                    font.setPointSize(8)
                elif max(len(line)
                         for line in lines) > 10:
                    font.setPointSizeF(7.5)
                else:
                    font.setPointSize(9)
                button.setFont(font)
            else:
                button.setFixedSize(self.COMPACT_WIDTH,
                                    self.COMPACT_HEIGHT)
                compact_icon = (28 if icons_enabled()
                                else self.COMPACT_ICON)
                button.setIconSize(QtCore.QSize(
                    compact_icon, compact_icon))
                if icon is not None:
                    button.setToolButtonStyle(
                        QtCore.Qt.ToolButtonIconOnly)
                else:
                    # No icon yet for this tool: show its name
                    # (shortened by the button) rather than a
                    # blank button; the tooltip has the rest.
                    button.setToolButtonStyle(
                        QtCore.Qt.ToolButtonTextOnly)
                    button.setText(
                        self._wrap_label(label, 6))
                    font = button.font()
                    font.setPointSize(7)
                    button.setFont(font)
            if icon is not None:
                button.setIcon(icon)
            if command is None:
                button.setEnabled(False)
                button.setToolTip(
                    "%s. %s" % (label, reason or _NOT_YET))
            else:
                button.setToolTip(label)
                button.clicked.connect(
                    lambda _checked=False, cmd=command:
                        _run_ribbon_command(cmd))
            if command == _FINISH_SKETCH_COMMAND:
                # The prominent end panel: big green Finish
                # Sketch, as in the reference layout.
                button.setStyleSheet(
                    "QToolButton { background: #2e7d32; "
                    "color: white; font-weight: bold; "
                    "border-radius: 6px; }")
                button.setToolTip(
                    "Finish Sketch: close the sketch and "
                    "return to the feature flow.")
            if command and command.startswith(
                    _CONSTRAINT_COMMAND_PREFIX):
                button.setCheckable(True)
            tools_row.addWidget(button)
            buttons.append(button)
            if label not in self._tool_buttons:
                self._tool_buttons[label] = button
        tools_row.addStretch(1)
        layout.addLayout(tools_row)
        # Panel name + chevron: opens the full panel list, so
        # every tool is reachable however narrow the window.
        # A plain button, not a menu button: the chevron is
        # in the caption text, centred with the name, with no
        # extra menu arrow at the edge.
        caption = QtWidgets.QPushButton(
            panel_name + " ▾" if panel_name else "▾",
            panel)
        caption.setObjectName(
            "ModernChromePanelLabel_" + panel_name)
        caption.setToolTip(
            "All %s tools" % panel_name if panel_name
            else "More tools in this group")
        caption.setFlat(True)
        caption.setSizePolicy(
            QtWidgets.QSizePolicy.Expanding,
            QtWidgets.QSizePolicy.Preferred)
        menu = QtWidgets.QMenu(panel)
        menu.setObjectName(
            "ModernChromePanelMenu_" + panel_name)
        actions = []
        for label, command, reason in tools:
            action = self._tool_action(
                menu, panel_name, label, command, reason)
            actions.append(action)
            if label not in self._tool_buttons:
                self._tool_buttons[label] = action
        caption.clicked.connect(
            lambda _checked=False, m=menu, c=caption:
                m.popup(c.mapToGlobal(
                    QtCore.QPoint(0, c.height()))))
        layout.addWidget(caption)
        return {
            "name": panel_name,
            "widget": panel,
            "caption": caption,
            "menu": menu,
            "buttons": buttons,
            "visible_labels": [t[0] for t in visible_tools],
            "dropdown_labels": [t[0] for t in tools],
            "dropdown_actions": actions,
            "all_labels": [t[0] for t in tools],
            "all_tools": list(tools),
            "visible_tools": list(visible_tools),
        }

    def _build_ui1_panel(self, panel_name, tools):
        """UI-1 panel, unchanged: first four text buttons, a
        chevron button for the remainder, plain caption."""
        from PySide import QtCore, QtWidgets

        panel = QtWidgets.QWidget(self._panel_host)
        panel.setObjectName("ModernChromePanel_" + panel_name)
        layout = QtWidgets.QVBoxLayout(panel)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.setSpacing(1)
        tools_row = QtWidgets.QHBoxLayout()
        tools_row.setSpacing(1)
        shown_tools = tools[:4]
        overflow_tools = tools[4:]
        buttons = []
        for label, command, reason in shown_tools:
            button = QtWidgets.QPushButton(label, panel)
            button.setObjectName("ModernChromeTool_" + label)
            icon = _tool_icon(command, label)
            if icon is not None:
                button.setIcon(icon)
            if command is None:
                button.setEnabled(False)
                button.setToolTip(
                    "%s. %s" % (label, reason or _NOT_YET))
            else:
                button.setToolTip(label)
                button.clicked.connect(
                    lambda _checked=False, cmd=command:
                        _run_ribbon_command(cmd))
            if command == _FINISH_SKETCH_COMMAND:
                button.setStyleSheet(
                    "QPushButton { background: #2e7d32; "
                    "color: white; font-weight: bold; "
                    "border-radius: 6px; }")
                button.setToolTip(
                    "Finish Sketch: close the sketch and "
                    "return to the feature flow.")
            if command and command.startswith(
                    _CONSTRAINT_COMMAND_PREFIX):
                button.setCheckable(True)
            tools_row.addWidget(button)
            buttons.append(button)
            self._tool_buttons[label] = button
        menu = None
        actions = []
        more = None
        if overflow_tools:
            more = QtWidgets.QPushButton("▾", panel)
            more.setObjectName(
                "ModernChromePanelMore_" + panel_name)
            more.setToolTip("More %s tools" % panel_name)
            menu = QtWidgets.QMenu(panel)
            menu.setObjectName(
                "ModernChromePanelMenu_" + panel_name)
            for label, command, reason in overflow_tools:
                action = menu.addAction(label)
                action.setObjectName(
                    "ModernChromeTool_" + label)
                icon = _tool_icon(command, label)
                if icon is not None:
                    action.setIcon(icon)
                if command is None:
                    action.setEnabled(False)
                    action.setToolTip(
                        "%s. %s" % (label, reason or _NOT_YET))
                else:
                    action.triggered.connect(
                        lambda _checked=False, cmd=command:
                            _run_ribbon_command(cmd))
                actions.append(action)
                self._tool_buttons[label] = action
            more.setMenu(menu)
            tools_row.addWidget(more)
        layout.addLayout(tools_row)
        caption = QtWidgets.QLabel(panel_name, panel)
        caption.setAlignment(QtCore.Qt.AlignCenter)
        caption.setObjectName(
            "ModernChromePanelLabel_" + panel_name)
        layout.addWidget(caption)
        return {
            "name": panel_name,
            "widget": panel,
            "caption": caption,
            "menu": menu,
            "more": more,
            "buttons": buttons,
            "visible_labels": [t[0] for t in shown_tools],
            "dropdown_labels": [t[0] for t in overflow_tools],
            "dropdown_actions": actions,
            "all_labels": [t[0] for t in tools],
            "all_tools": list(tools),
            "visible_tools": list(shown_tools),
        }



def _ensure_ribbon_dock(mw):
    global _RIBBON
    from PySide import QtCore, QtWidgets

    dock = mw.findChild(QtWidgets.QDockWidget,
                        RIBBON_DOCK_OBJECT_NAME)
    if dock is None:
        _RIBBON = _Ribbon(mw)
        dock = QtWidgets.QDockWidget(RIBBON_DOCK_TITLE, mw)
        dock.setObjectName(RIBBON_DOCK_OBJECT_NAME)
        dock.setWidget(_RIBBON.widget)
        dock.setAllowedAreas(QtCore.Qt.TopDockWidgetArea)
        dock.setFeatures(
            QtWidgets.QDockWidget.NoDockWidgetFeatures)
        # No dock title bar in the modern layout.
        dock.setTitleBarWidget(QtWidgets.QWidget(dock))
        mw.addDockWidget(QtCore.Qt.TopDockWidgetArea, dock)
    return dock


def ribbon_widget():
    return _RIBBON


# ---------------------------------------------------------------------------
# Browser widget: document tree on the left.
#
# UI-1: document > bodies > features, click-to-select.
# UI-4 (switch ``modern_chrome_browser``, default ON) completes
# it: BROWSER header, eye visibility toggles, Document
# Settings (units, design type) and Named Views (standard
# views plus views the user saves into the document) nodes,
# the origin under its body, a right-click menu (show or
# hide, isolate with a way back, make active, rename, move,
# delete through the delete guard), active-body highlighting,
# and drag reorder where the model allows it.  OFF is the
# UI-3 browser exactly.
# ---------------------------------------------------------------------------

_STANDARD_VIEWS = (
    ("Home", "viewIsometric"),
    ("Top", "viewTop"),
    ("Front", "viewFront"),
    ("Right", "viewRight"),
    ("Back", "viewRear"),
    ("Left", "viewLeft"),
    ("Bottom", "viewBottom"),
)

_EYE_ICONS = {}


def _eye_icon(visible):
    """Drawn-by-us eye for the visibility column: open eye
    when shown, grey eye with a slash when hidden."""
    if visible in _EYE_ICONS:
        return _EYE_ICONS[visible]
    from PySide import QtCore, QtGui

    pixmap = QtGui.QPixmap(20, 20)
    pixmap.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(pixmap)
    painter.setRenderHint(QtGui.QPainter.Antialiasing)
    colour = (QtGui.QColor(70, 70, 70) if visible
              else QtGui.QColor(170, 170, 170))
    painter.setPen(QtGui.QPen(colour, 1.6))
    painter.setBrush(QtCore.Qt.NoBrush)
    painter.drawEllipse(2, 5, 16, 10)
    painter.setBrush(colour)
    painter.drawEllipse(8, 8, 4, 4)
    if not visible:
        painter.setPen(QtGui.QPen(colour, 1.8))
        painter.drawLine(3, 17, 17, 3)
    painter.end()
    icon = QtGui.QIcon(pixmap)
    _EYE_ICONS[visible] = icon
    return icon


def _is_solid_feature(obj):
    return (obj is not None
            and obj.TypeId.startswith("PartDesign::")
            and obj.TypeId != "PartDesign::Body"
            and "BaseFeature" in obj.PropertiesList)


def _object_visible(obj):
    try:
        return bool(obj.ViewObject.Visibility)
    except Exception:
        return False


def _set_object_visible(obj, visible):
    try:
        obj.ViewObject.Visibility = bool(visible)
        return True
    except Exception:
        return False


def _body_solid_features(body):
    """The body's solid features, in build order.  Sketches,
    the origin and other helpers are not solid features."""
    return [child for child in getattr(body, "Group", []) or []
            if _is_solid_feature(child)]


def _body_solid_visible(body):
    """True when the body's solid is showing: any solid
    feature visible.  A body with no solid feature yet has
    no solid to show, so its eye reads its own state."""
    solids = _body_solid_features(body)
    if not solids:
        return _object_visible(body)
    return any(_object_visible(feature) for feature in solids)


def _eye_visible(obj):
    """What a browser eye reads for ``obj``.  A body's eye is
    its solid only, never the body container: hiding the
    container hid every sketch in the body with it, which
    is not how the reference layout behaves.  Every other
    row reads its own visibility."""
    if obj is not None and obj.TypeId == "PartDesign::Body":
        return _body_solid_visible(obj)
    return _object_visible(obj)


def _set_eye_visible(obj, visible):
    """Set what a browser eye controls for ``obj``.

    Body: the solid only.  Hiding turns every solid feature
    off; showing turns the current feature (the tip) on
    and the earlier solid features off, so exactly one
    solid shows.  The body container itself is left
    visible either way, so sketches and the origin keep
    their own independent visibility.  A body with no
    solid feature has nothing for the eye to hide, so the
    eye leaves it (and its sketches) alone.

    Everything else (sketch, solid feature, origin, origin
    plane or axis, component, assembly, instance, joint):
    that object's own visibility, exactly as before.  A
    component or assembly eye therefore still shows or
    hides the whole component, children included."""
    if obj is None:
        return False
    if obj.TypeId != "PartDesign::Body":
        return _set_object_visible(obj, visible)
    solids = _body_solid_features(obj)
    if not solids:
        return False
    # The container stays visible so independent rows
    # (sketches, origin) can show while the solid is hid.
    _set_object_visible(obj, True)
    if not visible:
        for feature in solids:
            _set_object_visible(feature, False)
        return True
    tip = getattr(obj, "Tip", None)
    shown = tip if tip in solids else solids[-1]
    for feature in solids:
        _set_object_visible(feature, feature is shown)
    return True


def _show_eye_containers(doc, obj):
    """Showing a row inside a body must really show it: if
    an older session hid the body container (which hid
    every sketch with it), showing a sketch, feature or
    origin row turns the container back on without
    touching any solid feature's own eye."""
    if doc is None or obj is None:
        return
    for holder in doc.Objects:
        if holder.TypeId not in ("PartDesign::Body",
                                 "App::Part",
                                 "Assembly::AssemblyObject"):
            continue
        origin = getattr(holder, "Origin", None)
        if obj is origin:
            _set_object_visible(holder, True)
            return
        if origin is not None and obj in (
                getattr(origin, "OriginFeatures", []) or []):
            _set_object_visible(holder, True)
            _set_object_visible(origin, True)
            return
        if obj in (getattr(holder, "Group", []) or []):
            _set_object_visible(holder, True)
            return


def _document_units_label(doc):
    """Document Settings units row, "Units: mm, kg" style:
    the length and mass units of the document's own unit
    system, read from the document -- never assumed.  A
    document set to inches and pounds reads "Units: in,
    lb"; the plain system name is the fallback."""
    system = getattr(doc, "UnitSystem", "") or ""
    try:
        choices = doc.getEnumerationsOfProperty(
            "UnitSystem")
        index = choices.index(system)
        length = App.Units.schemaTranslate(
            App.Units.Quantity("1 m"), index)[2]
        mass = App.Units.schemaTranslate(
            App.Units.Quantity("1 kg"), index)[2]
        if length and mass:
            return "Units: %s, %s" % (length, mass)
    except Exception:
        pass
    return "Units: %s" % system


def _make_browser_tree(parent, owner):
    """QTreeWidget subclass instance with drop handling that
    routes through the owner's model move, never a bare
    visual move: the tree is rebuilt from the model after
    every drop, so what shows is always model truth."""
    from PySide import QtCore, QtWidgets

    class Tree(QtWidgets.QTreeWidget):
        def dragEnterEvent(self, event):
            if owner._drag_source() is not None:
                event.acceptProposedAction()
            else:
                event.ignore()

        def dragMoveEvent(self, event):
            if owner._drag_source() is not None:
                event.acceptProposedAction()
            else:
                event.ignore()

        def dropEvent(self, event):
            source = owner._drag_source()
            target = self.itemAt(event.position().toPoint()) \
                if hasattr(event, "position") else \
                self.itemAt(event.pos())
            position = self.dropIndicatorPosition()
            event.ignore()
            if source is not None and target is not None:
                owner._on_drop(source, target, position)

    tree = Tree(parent)
    tree.setObjectName("ModernChromeBrowserTree")
    tree.setHeaderHidden(True)
    return tree


class _Browser(object):
    def __init__(self, parent):
        from PySide import QtCore, QtWidgets

        self.widget = QtWidgets.QWidget(parent)
        self.widget.setObjectName("ModernChromeBrowser")
        layout = QtWidgets.QVBoxLayout(self.widget)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self.header = QtWidgets.QLabel("BROWSER", self.widget)
        self.header.setObjectName("ModernChromeBrowserHeader")
        font = self.header.font()
        font.setBold(True)
        font.setPointSize(max(8, font.pointSize() - 1))
        self.header.setFont(font)
        layout.addWidget(self.header)
        self.tree = _make_browser_tree(self.widget, self)
        self.tree.itemClicked.connect(self._on_item_clicked)
        self.tree.itemDoubleClicked.connect(
            self._on_item_double_clicked)
        self.tree.itemChanged.connect(self._on_item_changed)
        self.tree.setContextMenuPolicy(
            QtCore.Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(
            self._on_context_menu)
        layout.addWidget(self.tree)
        self._signature = None
        self._building = False
        self._isolated = {}   # doc name -> {obj name: was visible}
        # UI-11: the component instance last made active from
        # this browser (doc name, object name).  Activation
        # itself lands on the shared definition, so the
        # instance marker is remembered here.
        self._active_instance = None
        self.last_message = ""
        self.refresh()
        self._timer = QtCore.QTimer(self.widget)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    # -- model reading ----------------------------------------

    def _active_body_name(self):
        try:
            import FreeCADGui as Gui

            view = Gui.ActiveDocument.ActiveView
            active = view.getActiveObject("Body")
            if active is not None:
                return (App.ActiveDocument.Name, active.Name)
        except Exception:
            pass
        return (None, None)

    def _active_names(self):
        """UI-11: (doc name, {role: object name}) for the
        active body / component definition / assembly in the
        active view.  Roles are the view's own active-object
        keys, read exactly as the guided panels read them."""
        names = {}
        try:
            import FreeCADGui as Gui

            view = Gui.ActiveDocument.ActiveView
            for role in ("Body", "pdbody", "part", "assembly"):
                try:
                    active = view.getActiveObject(role)
                except Exception:
                    active = None
                if active is not None:
                    names[role] = active.Name
            return (App.ActiveDocument.Name, names)
        except Exception:
            return (None, names)

    def _saved_views(self, doc):
        import json

        try:
            raw = (doc.Meta or {}).get("ModernNamedViews", "")
            views = json.loads(raw) if raw else {}
            if isinstance(views, dict):
                return dict((str(k), str(v))
                            for k, v in views.items())
        except Exception:
            pass
        return {}

    def _active_configuration(self, doc):
        """The document's active configuration name for the
        Document Settings marker, "" when the switch is
        off or the document has none.  Call-time import,
        same Mod, Gui layer."""
        if not configurations_enabled():
            return ""
        try:
            import ModernDisplayConfigurations as _Config

            return _Config.active_configuration_name(doc)
        except Exception:
            return ""

    def _document_signature(self):
        parts = [browser_tools_enabled(),
                 assembly_chrome_enabled(),
                 configurations_enabled(),
                 self._active_body_name(),
                 self._active_names(), self._active_instance]
        for name in sorted(App.listDocuments()):
            doc = App.getDocument(name)
            parts.append((name, doc.Label,
                          str(getattr(doc, "UnitSystem", "")),
                          tuple(sorted(self._saved_views(doc))),
                          self._active_configuration(doc)))
            for obj in doc.Objects:
                group = tuple(
                    child.Name
                    for child in getattr(obj, "Group", []) or [])
                tip = getattr(obj, "Tip", None)
                linked = getattr(obj, "LinkedObject", None)
                ground = getattr(obj, "ObjectToGround", None)
                parts.append((obj.Name, obj.Label, obj.TypeId,
                              _object_visible(obj), group,
                              tip.Name if tip is not None else "",
                              bool(getattr(obj, "Suppressed",
                                           False)),
                              linked.Name if linked is not None
                              else "",
                              ground.Name if ground is not None
                              else ""))
        return tuple(parts)

    def _message(self, text):
        self.last_message = text
        try:
            mw = _main_window()
            if mw is not None and mw.statusBar() is not None:
                mw.statusBar().showMessage(text, 8000)
        except Exception:
            pass

    # -- building ---------------------------------------------

    def refresh(self, force=False):
        try:
            signature = self._document_signature()
        except Exception:
            return
        if not force and signature == self._signature:
            return
        self._signature = signature
        from PySide import QtCore, QtWidgets

        expanded = set()
        current_key = [None]

        def collect(item):
            data = item.data(0, 0x0100)
            if isinstance(data, dict):
                if item.isExpanded():
                    expanded.add(data.get("key"))
                if item is self.tree.currentItem():
                    current_key[0] = data.get("key")
            for index in range(item.childCount()):
                collect(item.child(index))

        for index in range(self.tree.topLevelItemCount()):
            collect(self.tree.topLevelItem(index))
        if not expanded:
            expanded = None   # first build: expand the roots

        self._building = True
        try:
            self.tree.clear()
            if browser_tools_enabled():
                self._build_complete(expanded)
            else:
                self._build_plain()
        finally:
            self._building = False
        if current_key[0]:
            item = self._item_for_key(current_key[0])
            if item is not None:
                self.tree.setCurrentItem(item)

    def _build_plain(self):
        """The UI-3 browser exactly: one column, no header,
        document > bodies > features plus ungrouped objects."""
        from PySide import QtCore, QtWidgets

        self.header.hide()
        self.widget.setMinimumWidth(0)
        self.tree.setColumnCount(1)
        self.tree.setDragDropMode(
            QtWidgets.QAbstractItemView.NoDragDrop)
        self.tree.setContextMenuPolicy(QtCore.Qt.DefaultContextMenu)
        for name in sorted(App.listDocuments()):
            doc = App.getDocument(name)
            root = QtWidgets.QTreeWidgetItem(
                self.tree, [doc.Label or name])
            root.setData(0, 0x0100, ("", ""))
            bodies = [o for o in doc.Objects
                      if o.TypeId == "PartDesign::Body"]
            grouped = set()
            for body in bodies:
                body_item = QtWidgets.QTreeWidgetItem(
                    root, [body.Label])
                body_item.setData(0, 0x0100, (name, body.Name))
                grouped.add(body.Name)
                for child in getattr(body, "Group", []) or []:
                    grouped.add(child.Name)
                    item = QtWidgets.QTreeWidgetItem(
                        body_item, [child.Label])
                    item.setData(0, 0x0100, (name, child.Name))
                body_item.setExpanded(True)
            for obj in doc.Objects:
                if obj.Name in grouped:
                    continue
                item = QtWidgets.QTreeWidgetItem(
                    root, [obj.Label])
                item.setData(0, 0x0100, (name, obj.Name))
            root.setExpanded(True)

    def _item(self, parent, label, data, eye=None, active=False,
              editable=False, draggable=False, tooltip="",
              active_label="Active body. New features go here.",
              marker=""):
        from PySide import QtCore, QtGui, QtWidgets

        item = QtWidgets.QTreeWidgetItem(parent, [label, "", ""])
        data = dict(data)
        data["eye"] = eye
        data["active"] = bool(active)
        item.setData(0, 0x0100, data)
        if eye is not None:
            item.setIcon(1, _eye_icon(bool(eye)))
            item.setToolTip(
                1, "Shown. Click the eye to hide it."
                if eye else "Hidden. Click the eye to show it.")
        if marker and not active:
            item.setText(2, marker)
            item.setToolTip(2, tooltip)
        if active:
            item.setText(2, "●")
            item.setToolTip(2, active_label)
            font = item.font(0)
            font.setBold(True)
            item.setFont(0, font)
            item.setBackground(
                0, QtGui.QBrush(QtGui.QColor(210, 228, 248)))
        if tooltip:
            item.setToolTip(0, tooltip)
        flags = item.flags()
        if editable:
            flags |= QtCore.Qt.ItemIsEditable
        else:
            flags &= ~QtCore.Qt.ItemIsEditable
        if draggable:
            flags |= QtCore.Qt.ItemIsDragEnabled
        else:
            flags &= ~QtCore.Qt.ItemIsDragEnabled
        flags |= QtCore.Qt.ItemIsDropEnabled
        item.setFlags(flags)
        return item

    def _build_complete(self, expanded):
        from PySide import QtCore, QtWidgets

        self.header.show()
        # Wide enough for the Document Settings rows to
        # read in full (measured in the UI-4 screenshot).
        self.widget.setMinimumWidth(330)
        self.tree.setColumnCount(3)
        self.tree.setColumnWidth(1, 30)
        self.tree.setColumnWidth(2, 24)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(
            0, QtWidgets.QHeaderView.Stretch)
        self.tree.setDragEnabled(True)
        self.tree.setAcceptDrops(True)
        self.tree.setDragDropMode(
            QtWidgets.QAbstractItemView.InternalMove)
        self.tree.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        active_doc, active_body = self._active_body_name()

        for name in sorted(App.listDocuments()):
            doc = App.getDocument(name)
            bodies = [o for o in doc.Objects
                      if o.TypeId == "PartDesign::Body"]
            components = [o for o in doc.Objects
                          if o.TypeId in ("App::Part",
                                          "Assembly::AssemblyObject")]
            grouped = set()
            for holder in bodies + components:
                grouped.add(holder.Name)
                origin = getattr(holder, "Origin", None)
                if origin is not None:
                    grouped.add(origin.Name)
                    for feature in getattr(
                            origin, "OriginFeatures", []) or []:
                        grouped.add(feature.Name)
                for child in getattr(holder, "Group", []) or []:
                    grouped.add(child.Name)
            top_eye = any(_eye_visible(o)
                          for o in bodies + components) \
                if bodies or components else None
            root = self._item(
                self.tree, doc.Label or name,
                {"kind": "root", "doc": name, "obj": "",
                 "key": "root:" + name},
                eye=top_eye,
                tooltip="Right-click for document actions.")
            settings = self._item(
                root, "Document Settings",
                {"kind": "settings", "doc": name, "obj": "",
                 "key": "settings:" + name})
            self._item(
                settings, _document_units_label(doc),
                {"kind": "units", "doc": name, "obj": "",
                 "key": "units:" + name},
                tooltip="Right-click to open preferences.")
            self._item(
                settings, "Part Design",
                {"kind": "design_type", "doc": name, "obj": "",
                 "key": "design:" + name},
                tooltip="Part design in this document, "
                        "matching the ribbon tabs.")
            active_configuration = \
                self._active_configuration(doc)
            if active_configuration:
                self._item(
                    settings,
                    "Configuration: %s"
                    % active_configuration,
                    {"kind": "configuration",
                     "doc": name, "obj": "",
                     "key": "configuration:" + name},
                    tooltip="The active configuration: "
                            "the variant the model "
                            "shows. Switch it in the "
                            "Configuration Table.")
            views = self._item(
                root, "Named Views",
                {"kind": "named_views", "doc": name, "obj": "",
                 "key": "views:" + name},
                tooltip="Click a view to go to it. Right-click "
                        "to save the current view.")
            for label, _method in _STANDARD_VIEWS:
                self._item(
                    views, label,
                    {"kind": "standard_view", "doc": name,
                     "obj": "", "view": label,
                     "key": "view:%s:%s" % (name, label)},
                    tooltip="Go to the %s view." % label)
            for label in sorted(self._saved_views(doc)):
                self._item(
                    views, label,
                    {"kind": "saved_view", "doc": name, "obj": "",
                     "view": label,
                     "key": "saved:%s:%s" % (name, label)},
                    editable=True,
                    tooltip="Saved view. Click to go to it.")
            if assembly_chrome_enabled():
                self._build_assembly_folders(
                    root, doc, bodies, components, grouped,
                    active_doc, active_body)
            else:
                if bodies:
                    folder = self._item(
                        root, "Bodies",
                        {"kind": "folder", "doc": name,
                         "obj": "", "folder": "bodies",
                         "key": "bodies:" + name},
                        eye=any(_eye_visible(b)
                                for b in bodies))
                    for body in bodies:
                        self._build_body(
                            folder, doc, body,
                            name == active_doc
                            and body.Name == active_body)
                if components:
                    folder = self._item(
                        root, "Components",
                        {"kind": "folder", "doc": name,
                         "obj": "", "folder": "components",
                         "key": "components:" + name},
                        eye=any(_object_visible(c)
                                for c in components))
                    for component in components:
                        self._build_component(
                            folder, doc, component)
            others = [o for o in doc.Objects
                      if o.Name not in grouped]
            if others:
                folder = self._item(
                    root, "Other objects",
                    {"kind": "folder", "doc": name, "obj": "",
                     "folder": "other",
                     "key": "other:" + name},
                    eye=any(_object_visible(o) for o in others))
                for obj in others:
                    self._item(
                        folder, obj.Label,
                        {"kind": "object", "doc": name,
                         "obj": obj.Name,
                         "key": "obj:%s:%s" % (name, obj.Name)},
                        eye=_object_visible(obj), editable=True)
            self._apply_expansion(root, expanded)

    def _apply_expansion(self, item, expanded):
        data = item.data(0, 0x0100)
        if expanded is None:
            item.setExpanded(
                isinstance(data, dict)
                and data.get("kind") in (
                    "root", "folder", "body", "component",
                    "assembly", "instance", "relationships"))
        elif isinstance(data, dict):
            item.setExpanded(data.get("key") in expanded)
        for index in range(item.childCount()):
            self._apply_expansion(item.child(index), expanded)

    def _build_origin(self, parent, doc, holder,
                      key_prefix="", shared=False):
        origin = getattr(holder, "Origin", None)
        if origin is None:
            return
        item = self._item(
            parent, "Origin",
            {"kind": "origin", "doc": doc.Name,
             "obj": origin.Name, "shared": shared,
             "key": "%sobj:%s:%s"
                    % (key_prefix, doc.Name, origin.Name)},
            eye=_object_visible(origin),
            tooltip="Origin planes and axes. Hidden until "
                    "you show them.")
        for feature in getattr(origin, "OriginFeatures", []) or []:
            self._item(
                item, feature.Label,
                {"kind": "origin_feature", "doc": doc.Name,
                 "obj": feature.Name, "shared": shared,
                 "key": "%sobj:%s:%s"
                        % (key_prefix, doc.Name,
                           feature.Name)},
                eye=_object_visible(feature))

    def _build_body(self, parent, doc, body, active,
                    key_prefix="", shared=False):
        item = self._item(
            parent, body.Label,
            {"kind": "body", "doc": doc.Name, "obj": body.Name,
             "shared": shared,
             "key": "%sobj:%s:%s"
                    % (key_prefix, doc.Name, body.Name)},
            eye=_body_solid_visible(body), active=active,
            editable=not shared,
            tooltip=(("Shared definition: every instance of "
                      "this component uses this body. "
                      if shared else
                      "Active body. New features go here. "
                      if active else
                      "Right-click and choose Make active to "
                      "build here. ")
                     + "The eye shows or hides the solid "
                       "only; sketches keep their own eyes."))
        self._build_origin(item, doc, body,
                           key_prefix=key_prefix, shared=shared)
        for child in getattr(body, "Group", []) or []:
            self._item(
                item, child.Label,
                {"kind": "feature", "doc": doc.Name,
                 "obj": child.Name, "parent": body.Name,
                 "shared": shared,
                 "key": "%sobj:%s:%s"
                        % (key_prefix, doc.Name, child.Name)},
                eye=_object_visible(child),
                editable=not shared,
                draggable=not shared,
                tooltip=("Shared definition: every instance "
                         "of this component uses this feature."
                         if shared else
                         "Drag to reorder inside this body."))
        return item

    def _build_component(self, parent, doc, component):
        item = self._item(
            parent, component.Label,
            {"kind": "component", "doc": doc.Name,
             "obj": component.Name,
             "key": "obj:%s:%s" % (doc.Name, component.Name)},
            eye=_object_visible(component), editable=True)
        self._build_origin(item, doc, component)
        for child in getattr(component, "Group", []) or []:
            if child.TypeId == "PartDesign::Body":
                self._build_body(item, doc, child, False)
            else:
                self._item(
                    item, child.Label,
                    {"kind": "object", "doc": doc.Name,
                     "obj": child.Name, "parent": component.Name,
                     "key": "obj:%s:%s" % (doc.Name, child.Name)},
                    eye=_object_visible(child), editable=True,
                    draggable=True)
        return item

    # -- UI-11 assembly browser structure -----------------------
    # An assembly is a component tree: linked instances with
    # their instance number, the definition each instance
    # links to underneath it, and a Relationships folder for
    # the joints.  Bodies and definitions that live inside
    # an assembly or a linked definition are shown there
    # only, never duplicated at the top level.

    def _descendant_names(self, holder):
        names = set()
        stack = [holder]
        while stack:
            obj = stack.pop()
            if obj.Name in names:
                continue
            names.add(obj.Name)
            origin = getattr(obj, "Origin", None)
            if origin is not None:
                names.add(origin.Name)
                for feature in getattr(
                        origin, "OriginFeatures", []) or []:
                    names.add(feature.Name)
            for child in getattr(obj, "Group", []) or []:
                stack.append(child)
            for joint in _assembly_joint_objects(obj) \
                    if obj.TypeId == \
                    "Assembly::AssemblyObject" else []:
                names.add(joint.Name)
        return names

    def _build_assembly_folders(self, root, doc, bodies,
                                components, grouped,
                                active_doc, active_body):
        name = doc.Name
        assemblies = [o for o in components
                      if o.TypeId
                      == "Assembly::AssemblyObject"]
        definitions = [o for o in components
                       if o.TypeId == "App::Part"]
        # Definitions linked from an assembly instance are
        # shown under that instance, not at the top level.
        linked_names = set()
        for assembly in assemblies:
            for child in getattr(assembly, "Group", []) or []:
                linked = getattr(child, "LinkedObject", None)
                if linked is not None \
                        and linked.Document is doc:
                    linked_names.add(linked.Name)
        nested = set()
        for assembly in assemblies:
            nested |= self._descendant_names(assembly)
            # A linked definition of any kind (part, body or
            # plain solid) belongs to its instances, not to
            # Other objects.
            for child in getattr(assembly, "Group", []) or []:
                linked = getattr(child, "LinkedObject", None)
                if linked is not None \
                        and linked.Document is doc:
                    nested |= self._descendant_names(linked)
        grouped |= nested

        def parent_group(obj):
            try:
                return obj.getParentGeoFeatureGroup()
            except Exception:
                return None

        top_bodies = [b for b in bodies
                      if parent_group(b) is None
                      and b.Name not in nested]
        if top_bodies:
            folder = self._item(
                root, "Bodies",
                {"kind": "folder", "doc": name, "obj": "",
                 "folder": "bodies", "key": "bodies:" + name},
                eye=any(_eye_visible(b)
                        for b in top_bodies))
            for body in top_bodies:
                self._build_body(
                    folder, doc, body,
                    name == active_doc
                    and body.Name == active_body)
        root_assemblies = [
            a for a in assemblies
            if parent_group(a) is None]
        top_definitions = [
            d for d in definitions
            if d.Name not in linked_names
            and parent_group(d) is None]
        tops = root_assemblies + top_definitions
        if tops:
            folder = self._item(
                root, "Components",
                {"kind": "folder", "doc": name, "obj": "",
                 "folder": "components",
                 "key": "components:" + name},
                eye=any(_object_visible(c) for c in tops),
                tooltip="Assemblies and components. "
                        "Right-click one to make it active.")
            for assembly in root_assemblies:
                self._build_assembly(folder, doc, assembly)
            for definition in top_definitions:
                self._build_component(folder, doc, definition)

    def _grounded_names(self, assembly):
        grounded = set()
        for joint in _assembly_joint_objects(assembly):
            if _joint_like_kind(joint) == "ground":
                target = getattr(joint, "ObjectToGround",
                                 None)
                if target is not None:
                    grounded.add(target.Name)
        return grounded

    def _build_assembly(self, parent, doc, assembly,
                        key_prefix="", seen=()):
        _active_doc, active = self._active_names()
        is_active = (doc.Name == _active_doc
                     and active.get("assembly")
                     == assembly.Name)
        item = self._item(
            parent, assembly.Label,
            {"kind": "assembly", "doc": doc.Name,
             "obj": assembly.Name,
             "key": "%sobj:%s:%s"
                    % (key_prefix, doc.Name, assembly.Name)},
            eye=_object_visible(assembly), active=is_active,
            editable=True,
            active_label="Active assembly. New components "
                         "and joints go here.",
            tooltip="Active assembly. Right-click for "
                    "component and joint actions."
            if is_active else
            "Assembly. Right-click and choose Make active "
            "to work in it.")
        self._build_origin(item, doc, assembly,
                           key_prefix=key_prefix)
        self._build_relationships(item, doc, assembly,
                                  key_prefix=key_prefix)
        grounded = self._grounded_names(assembly)
        children = [c for c in getattr(assembly, "Group", [])
                    or []
                    if c.TypeId != "Assembly::JointGroup"
                    and _joint_like_kind(c) is None]
        counts = {}
        numbers = {}
        for child in children:
            linked = getattr(child, "LinkedObject", None)
            if linked is not None:
                counts[linked.Name] = \
                    counts.get(linked.Name, 0) + 1
                numbers[child.Name] = counts[linked.Name]
        for child in children:
            self._build_instance(
                item, doc, assembly, child,
                grounded=child.Name in grounded,
                number=numbers.get(child.Name, 1),
                key_prefix=key_prefix, seen=seen)
        return item

    def _build_instance(self, parent, doc, assembly, child,
                        grounded=False, number=1,
                        key_prefix="", seen=()):
        linked = getattr(child, "LinkedObject", None)
        is_link = linked is not None and child.TypeId in (
            "App::Link", "Assembly::AssemblyLink")
        if is_link:
            base = linked.Label
            if not child.Label.startswith(linked.Label):
                base = child.Label
            external = linked.Document is not doc
            label = "%s :%d (linked%s)" % (
                base, number,
                ", other file" if external else "")
            tooltip = (
                "Linked component, instance %d of %s%s. "
                "Right-click and choose Make active to "
                "edit the shared definition."
                % (number, linked.Label,
                   " in another file" if external else ""))
        else:
            label = child.Label
            tooltip = ("Component in this assembly. "
                       "Right-click and choose Make active "
                       "to work on it.")
        if grounded:
            tooltip += " Grounded: it cannot move."
        is_active = self._active_instance == (doc.Name,
                                              child.Name)
        item = self._item(
            parent, label,
            {"kind": "instance", "doc": doc.Name,
             "obj": child.Name, "parent": assembly.Name,
             "linked": linked.Name if is_link else "",
             "grounded": bool(grounded),
             "key": "%sobj:%s:%s"
                    % (key_prefix, doc.Name, child.Name)},
            eye=_object_visible(child), active=is_active,
            active_label="Active component. New features "
                         "go to its definition.",
            marker="\u2693" if grounded else "",
            tooltip=tooltip)
        if is_link and linked.Name not in seen:
            self._build_linked_children(
                item, child, linked,
                key_prefix="%s%s:" % (key_prefix, child.Name),
                seen=seen + (linked.Name,))
        elif child.TypeId == "Assembly::AssemblyObject":
            # A nested assembly that is not a link: its own
            # tree hangs under this row.
            self._build_origin(item, doc, child,
                               key_prefix=key_prefix)
            self._build_relationships(
                item, doc, child, key_prefix=key_prefix)
        return item

    def _build_linked_children(self, parent, instance, linked,
                               key_prefix="", seen=()):
        """The shared definition under a linked instance:
        its origin and bodies, read as structure.  Renaming
        or deleting from here is refused in plain words --
        the definition is shared by every instance."""
        doc = linked.Document
        if linked.TypeId == "Assembly::AssemblyObject":
            self._build_assembly(parent, doc, linked,
                                 key_prefix=key_prefix,
                                 seen=seen)
            return
        self._build_origin(parent, doc, linked,
                           key_prefix=key_prefix, shared=True)
        for child in getattr(linked, "Group", []) or []:
            if child.TypeId == "PartDesign::Body":
                self._build_body(parent, doc, child, False,
                                 key_prefix=key_prefix,
                                 shared=True)
            elif child.TypeId == "App::Part":
                sub = self._item(
                    parent, child.Label,
                    {"kind": "component", "doc": doc.Name,
                     "obj": child.Name, "shared": True,
                     "key": "%sobj:%s:%s"
                            % (key_prefix, doc.Name,
                               child.Name)},
                    eye=_object_visible(child),
                    tooltip="Shared definition: every "
                            "instance uses this part.")
                self._build_origin(sub, doc, child,
                                   key_prefix=key_prefix,
                                   shared=True)
                for grandchild in getattr(
                        child, "Group", []) or []:
                    if grandchild.TypeId == \
                            "PartDesign::Body":
                        self._build_body(
                            sub, doc, grandchild, False,
                            key_prefix=key_prefix,
                            shared=True)
            else:
                self._item(
                    parent, child.Label,
                    {"kind": "object", "doc": doc.Name,
                     "obj": child.Name, "shared": True,
                     "parent": linked.Name,
                     "key": "%sobj:%s:%s"
                            % (key_prefix, doc.Name,
                               child.Name)},
                    eye=_object_visible(child),
                    tooltip="Shared definition: every "
                            "instance uses this.")

    def _joint_label(self, joint):
        kind = _joint_like_kind(joint)
        suppressed = bool(getattr(joint, "Suppressed",
                                  False))
        suffix = " (suppressed)" if suppressed else ""
        if kind == "ground":
            target = getattr(joint, "ObjectToGround", None)
            label = "Ground: %s" % (
                target.Label if target is not None
                else joint.Label)
            return label + suffix
        if kind == "rigid":
            members = getattr(joint, "ObjectsToRigidGroup",
                              []) or []
            return "Rigid group (%d components)%s" % (
                len(members), suffix)
        joint_type = getattr(joint, "JointType", "Joint")
        if joint.Label and joint.Label not in (
                joint_type, "Joint"):
            return joint.Label + suffix
        return "%s joint%s" % (joint_type, suffix)

    def _build_relationships(self, parent, doc, assembly,
                             key_prefix=""):
        joints = _assembly_joint_objects(assembly)
        folder = self._item(
            parent, "Relationships",
            {"kind": "relationships", "doc": doc.Name,
             "obj": assembly.Name,
             "key": "%srelationships:%s:%s"
                    % (key_prefix, doc.Name, assembly.Name)},
            eye=(any(_object_visible(j) for j in joints)
                 if joints else None),
            tooltip="Joints in this assembly. The eye "
                    "shows or hides every joint origin; "
                    "double-click a joint to edit it.")
        for joint in joints:
            kind = _joint_like_kind(joint)
            self._item(
                folder, self._joint_label(joint),
                {"kind": "joint", "doc": doc.Name,
                 "obj": joint.Name, "parent": assembly.Name,
                 "joint_kind": kind,
                 "key": "%sobj:%s:%s"
                        % (key_prefix, doc.Name, joint.Name)},
                eye=_object_visible(joint),
                tooltip="Joint origin %s. Click the eye to "
                        "%s it. Double-click to edit."
                        % ("shown" if _object_visible(joint)
                           else "hidden",
                           "hide" if _object_visible(joint)
                           else "show"))
        return folder

    # -- lookup -------------------------------------------------

    def _item_for_key(self, key):
        found = []

        def walk(item):
            data = item.data(0, 0x0100)
            if isinstance(data, dict) and data.get("key") == key:
                found.append(item)
            for index in range(item.childCount()):
                walk(item.child(index))

        for index in range(self.tree.topLevelItemCount()):
            walk(self.tree.topLevelItem(index))
        return found[0] if found else None

    def item_for(self, doc_name, obj_name):
        return self._item_for_key("obj:%s:%s" % (doc_name, obj_name))

    def _resolve(self, data):
        if not isinstance(data, dict):
            return None, None
        doc = App.getDocument(data.get("doc", "")) \
            if data.get("doc") in App.listDocuments() else None
        obj = doc.getObject(data.get("obj", "")) \
            if doc is not None and data.get("obj") else None
        return doc, obj

    # -- click / eye / rename -----------------------------------

    def _on_item_clicked(self, item, column):
        data = item.data(0, 0x0100)
        if not browser_tools_enabled():
            if not data or not data[1]:
                return
            try:
                import FreeCADGui as Gui

                Gui.Selection.clearSelection()
                Gui.Selection.addSelection(data[0], data[1])
            except Exception:
                pass
            return
        if not isinstance(data, dict):
            return
        if column == 1 and data.get("eye") is not None:
            self.toggle_visibility(item)
            return
        kind = data.get("kind")
        if kind in ("standard_view", "saved_view"):
            self.go_to_view(data.get("doc"), kind,
                            data.get("view"))
            return
        doc, obj = self._resolve(data)
        if obj is None:
            return
        try:
            import FreeCADGui as Gui

            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(doc.Name, obj.Name)
        except Exception:
            pass

    def _on_item_double_clicked(self, item, column):
        # UI-11 only; with the switch off a double-click in
        # the browser does exactly what it did before (the
        # click that selected the row).
        if not browser_tools_enabled() \
                or not assembly_chrome_enabled():
            return
        data = item.data(0, 0x0100)
        if not isinstance(data, dict):
            return
        doc, obj = self._resolve(data)
        if obj is None:
            return
        kind = data.get("kind")
        if kind == "joint":
            self.edit_joint(doc, obj)
        elif kind in ("assembly", "instance", "component"):
            self.make_active(doc, obj)

    def edit_joint(self, doc, obj):
        """Open the guided panel for a relationship object
        (joint, ground or rigid group).  Returns True when
        a panel opened."""
        try:
            import ModernDisplayAssembly as Assembly
        except Exception:
            return False
        kind = _joint_like_kind(obj)
        opened = False
        if kind == "joint":
            opened = Assembly.open_guided_joint_edit(obj)
        elif kind == "ground":
            opened = Assembly.open_guided_ground_edit(obj)
        elif kind == "rigid":
            opened = Assembly.open_guided_rigid_edit(obj)
        if not opened:
            self._message(
                "That joint could not be opened for editing "
                "\u2014 finish or cancel the open panel "
                "first.")
        return bool(opened)

    def drive_joint(self, doc, obj):
        """Drive entry point for one joint: select it and
        run the guided Drive Joints tool, which opens
        editing it with drive on."""
        import FreeCADGui as Gui

        Gui.setActiveDocument(doc.Name)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, obj.Name)
        Gui.runCommand("Modern_AssemblyDrive")
        return True

    def toggle_visibility(self, item):
        data = item.data(0, 0x0100)
        doc, obj = self._resolve(data)
        kind = data.get("kind")
        if kind == "root":
            targets = [o for o in doc.Objects
                       if o.TypeId in ("PartDesign::Body",
                                       "App::Part",
                                       "Assembly::AssemblyObject")]
        elif kind == "relationships":
            # The eye shows or hides every joint origin in
            # this assembly (UI-11).
            targets = _assembly_joint_objects(obj) \
                if obj is not None else []
            if not targets:
                self._message(
                    "No joints yet \u2014 make a joint first, "
                    "then its origin can be shown or hidden.")
                return False
            show = not all(_object_visible(t)
                           for t in targets)
            for target in targets:
                _set_object_visible(target, show)
            self.refresh(force=True)
            return True
        elif kind == "folder":
            targets = [o for o in doc.Objects
                       if o.TypeId in ("PartDesign::Body",
                                       "App::Part",
                                       "Assembly::AssemblyObject")]
            if data.get("folder") == "bodies":
                targets = [o for o in targets
                           if o.TypeId == "PartDesign::Body"]
            elif data.get("folder") == "components":
                if assembly_chrome_enabled():
                    # Only what the folder lists: root
                    # assemblies and unlinked definitions.
                    targets = []
                    for index in range(item.childCount()):
                        _d, child = self._resolve(
                            item.child(index).data(0, 0x0100))
                        if child is not None:
                            targets.append(child)
                else:
                    targets = [o for o in targets
                               if o.TypeId
                               != "PartDesign::Body"]
            else:
                targets = []
                for index in range(item.childCount()):
                    _d, child = self._resolve(
                        item.child(index).data(0, 0x0100))
                    if child is not None:
                        targets.append(child)
        elif obj is not None:
            targets = [obj]
        else:
            return False
        if not targets:
            return False
        # Eyes follow _set_eye_visible: a body target means
        # its solid only, so a folder or document eye hides
        # solids without hiding their sketches.
        show = not any(_eye_visible(o) for o in targets) \
            if kind in ("root", "folder") \
            else not _eye_visible(targets[0])
        changed = False
        for target in targets:
            if show:
                _show_eye_containers(doc, target)
            changed = _set_eye_visible(target, show) or changed
        if not changed:
            self._message(
                "Nothing to show or hide here yet \u2014 "
                "make a solid feature first.")
            return False
        self.refresh(force=True)
        return True

    def _on_item_changed(self, item, column):
        if self._building or column != 0 or item is None:
            return
        if not browser_tools_enabled():
            return
        data = item.data(0, 0x0100)
        if not isinstance(data, dict):
            return
        new_label = item.text(0).strip()
        if data.get("kind") == "saved_view":
            if new_label and new_label != data.get("view"):
                self.rename_saved_view(
                    data.get("doc"), data.get("view"), new_label)
            else:
                self.refresh(force=True)
            return
        doc, obj = self._resolve(data)
        if obj is None:
            return
        if not new_label:
            self._message("A name cannot be empty.")
            self.refresh(force=True)
            return
        if new_label != obj.Label:
            self.rename_object(doc, obj, new_label)

    def rename_object(self, doc, obj, new_label):
        doc.openTransaction("Rename in browser")
        obj.Label = new_label
        doc.commitTransaction()
        self.refresh(force=True)
        return True

    # -- named views ----------------------------------------------

    def go_to_view(self, doc_name, kind, view_name):
        import FreeCADGui as Gui

        if doc_name not in App.listDocuments():
            return False
        Gui.setActiveDocument(doc_name)
        view = Gui.getDocument(doc_name).ActiveView
        if kind == "standard_view":
            method = dict(_STANDARD_VIEWS).get(view_name)
            if method is None or view is None:
                return False
            getattr(view, method)()
            if view_name == "Home":
                view.fitAll()
            return True
        doc = App.getDocument(doc_name)
        camera = self._saved_views(doc).get(view_name)
        if not camera or view is None:
            self._message("That saved view is no longer there.")
            return False
        view.setCamera(camera)
        return True

    def save_named_view(self, doc_name, view_name):
        import json

        import FreeCADGui as Gui

        view_name = (view_name or "").strip()
        if not view_name:
            self._message("A view name cannot be empty.")
            return False
        if doc_name not in App.listDocuments():
            return False
        Gui.setActiveDocument(doc_name)
        view = Gui.getDocument(doc_name).ActiveView
        doc = App.getDocument(doc_name)
        views = self._saved_views(doc)
        views[view_name] = view.getCamera()
        meta = dict(doc.Meta or {})
        meta["ModernNamedViews"] = json.dumps(views)
        doc.openTransaction("Save named view")
        doc.Meta = meta
        doc.commitTransaction()
        self.refresh(force=True)
        return True

    def rename_saved_view(self, doc_name, old_name, new_name):
        import json

        if doc_name not in App.listDocuments() \
                or not (new_name or "").strip():
            self.refresh(force=True)
            return False
        doc = App.getDocument(doc_name)
        views = self._saved_views(doc)
        if old_name not in views:
            self.refresh(force=True)
            return False
        views[new_name.strip()] = views.pop(old_name)
        meta = dict(doc.Meta or {})
        meta["ModernNamedViews"] = json.dumps(views)
        doc.openTransaction("Rename saved view")
        doc.Meta = meta
        doc.commitTransaction()
        self.refresh(force=True)
        return True

    def delete_saved_view(self, doc_name, view_name):
        import json

        if doc_name not in App.listDocuments():
            return False
        doc = App.getDocument(doc_name)
        views = self._saved_views(doc)
        if view_name not in views:
            return False
        del views[view_name]
        meta = dict(doc.Meta or {})
        meta["ModernNamedViews"] = json.dumps(views)
        doc.openTransaction("Delete saved view")
        doc.Meta = meta
        doc.commitTransaction()
        self.refresh(force=True)
        return True

    # -- isolate / active -----------------------------------------

    def _top_level_objects(self, doc):
        return [o for o in doc.Objects
                if o.TypeId in ("PartDesign::Body", "App::Part",
                                "Assembly::AssemblyObject")]

    def isolate_object(self, doc, obj):
        tops = self._top_level_objects(doc)
        self._isolated[doc.Name] = dict(
            (o.Name, _object_visible(o)) for o in tops)
        keep = obj
        if obj.TypeId not in ("PartDesign::Body", "App::Part",
                              "Assembly::AssemblyObject"):
            for top in tops:
                if obj in (getattr(top, "Group", []) or []):
                    keep = top
                    break
        for top in tops:
            _set_object_visible(top, top is keep)
        _set_object_visible(obj, True)
        self._message(
            "Showing only %s. Right-click it and choose "
            "Show all again to bring the rest back." % obj.Label)
        self.refresh(force=True)
        return True

    def show_all(self, doc):
        prior = self._isolated.pop(doc.Name, None)
        for top in self._top_level_objects(doc):
            if prior is not None and top.Name in prior:
                _set_object_visible(top, prior[top.Name])
            else:
                _set_object_visible(top, True)
        self.refresh(force=True)
        return True

    def make_active(self, doc, obj):
        import FreeCADGui as Gui

        Gui.setActiveDocument(doc.Name)
        if assembly_chrome_enabled() and obj.TypeId in (
                "Assembly::AssemblyObject", "App::Link",
                "Assembly::AssemblyLink", "App::Part"):
            # UI-11 component activation, the same read the
            # guided panels use: an assembly enters edit, a
            # linked instance activates its shared
            # definition and is remembered as the active
            # component row.
            try:
                import ModernDisplayAssembly as Assembly

                Assembly.activate_object(obj)
            except Exception as exc:
                self._message(
                    "%s could not be made active (%s)."
                    % (obj.Label, exc))
                return False
            if obj.TypeId in ("App::Link",
                              "Assembly::AssemblyLink"):
                self._active_instance = (doc.Name, obj.Name)
            self._message(
                "%s is now the active assembly." % obj.Label
                if obj.TypeId
                == "Assembly::AssemblyObject" else
                "%s is now the active component."
                % obj.Label)
            self.refresh(force=True)
            return True
        view = Gui.ActiveDocument.ActiveView
        key = "Body" if obj.TypeId == "PartDesign::Body" else "Part"
        try:
            view.setActiveObject(key, obj)
        except Exception:
            self._message(
                "Only a body can be made active here.")
            return False
        self._message("%s is now the active body." % obj.Label
                      if key == "Body" else
                      "%s is now active." % obj.Label)
        self.refresh(force=True)
        return True

    def _ask_rename(self, doc, obj):
        from PySide import QtWidgets

        name, ok = QtWidgets.QInputDialog.getText(
            self.widget, "Rename",
            "Name for %s:" % obj.Label, text=obj.Label)
        if ok and name.strip():
            self.rename_object(doc, obj, name.strip())

    # -- delete -----------------------------------------------------

    def delete_object(self, doc, obj):
        """Delete through the standard command so the delete
        guard sees it, after scrubbing the rollback set
        (fail-closed: no scrub, no delete)."""
        import FreeCADGui as Gui

        try:
            import ModernDisplayTimeline as Timeline

            Timeline.remove_from_rollback_excluded(doc, obj)
        except Exception as exc:
            self._message(
                "Not deleted: the timeline could not be made "
                "safe first (%s)." % exc)
            return False
        Gui.setActiveDocument(doc.Name)
        Gui.Selection.clearSelection()
        Gui.Selection.addSelection(doc.Name, obj.Name)
        Gui.runCommand("Std_Delete")
        self.refresh(force=True)
        return True

    # -- reorder ----------------------------------------------------

    def _drag_source(self):
        if not browser_tools_enabled():
            return None
        item = self.tree.currentItem()
        if item is None:
            return None
        data = item.data(0, 0x0100)
        if isinstance(data, dict) \
                and data.get("kind") in ("feature", "object") \
                and data.get("parent"):
            return item
        return None

    def _on_drop(self, source, target, position):
        from PySide import QtWidgets

        below = position == QtWidgets.QAbstractItemView.BelowItem
        self.move_item(source, target, after=below)

    def move_item(self, source, target, after=False):
        sdata = source.data(0, 0x0100)
        tdata = target.data(0, 0x0100)
        if not isinstance(sdata, dict) \
                or not isinstance(tdata, dict):
            return False
        if sdata.get("doc") != tdata.get("doc"):
            self._message(
                "Things cannot be moved between documents "
                "in the browser.")
            return False
        doc, sobj = self._resolve(sdata)
        _d, tobj = self._resolve(tdata)
        if sobj is None or tobj is None or sobj is tobj:
            return False
        if sdata.get("kind") in ("origin", "origin_feature") \
                or tdata.get("kind") in ("origin",
                                         "origin_feature"):
            self._message(
                "Origin planes and axes stay in their "
                "standard order.")
            return False
        parent_name = sdata.get("parent")
        if not parent_name or tdata.get("parent") != parent_name:
            self._message(
                "Drag inside the same body or component to "
                "reorder. Bodies stay in the order they "
                "were created.")
            return False
        parent = doc.getObject(parent_name)
        return self._reorder_in_parent(doc, parent, sobj, tobj,
                                       after)

    def move_object_by(self, doc, obj, parent, delta):
        group = list(getattr(parent, "Group", []) or [])
        index = group.index(obj)
        neighbour_index = index + delta
        if neighbour_index < 0 or neighbour_index >= len(group):
            self._message("It is already at the %s."
                          % ("top" if delta < 0 else "bottom"))
            return False
        return self._reorder_in_parent(
            doc, parent, obj, group[neighbour_index],
            after=delta > 0)

    def _reorder_in_parent(self, doc, parent, sobj, tobj, after):
        group = list(getattr(parent, "Group", []) or [])
        if sobj not in group or tobj not in group:
            return False
        solids = [o for o in group if _is_solid_feature(o)]
        is_body = parent.TypeId == "PartDesign::Body"
        if is_body and solids:
            tip = getattr(parent, "Tip", None)
            if tip is not solids[-1]:
                self._message(
                    "Not moved: the timeline is rolled back. "
                    "Roll it to the end first, then reorder.")
                return False
            try:
                import ModernDisplayTimeline as Timeline

                if Timeline.rollback_excluded_names(doc):
                    self._message(
                        "Not moved: the timeline is rolled "
                        "back. Roll it to the end first, "
                        "then reorder.")
                    return False
            except Exception:
                pass
        new_group = [o for o in group if o is not sobj]
        insert_at = new_group.index(tobj) + (1 if after else 0)
        new_group.insert(insert_at, sobj)
        if new_group == group:
            return False
        doc.openTransaction("Reorder in browser")
        parent.Group = new_group
        if is_body and solids:
            new_solids = [o for o in new_group
                          if _is_solid_feature(o)]
            previous = None
            for feature in new_solids:
                feature.BaseFeature = previous
                previous = feature
            parent.Tip = new_solids[-1]
        doc.commitTransaction()
        doc.recompute()
        broken = []
        for obj in [parent] + new_group:
            state = str(getattr(obj, "State", ""))
            if "Invalid" in state or "Error" in state:
                broken.append(obj.Label)
        shape_ok = True
        if is_body:
            try:
                shape_ok = bool(parent.Shape) \
                    and parent.Shape.isValid()
            except Exception:
                shape_ok = False
        if broken or not shape_ok:
            doc.undo()
            doc.recompute()
            self._message(
                "Not moved: %s would not rebuild in that "
                "order, so nothing changed."
                % (", ".join(broken) or parent.Label))
            self.refresh(force=True)
            return False
        self.refresh(force=True)
        return True

    # -- context menu -----------------------------------------------

    def _on_context_menu(self, point):
        if not browser_tools_enabled():
            return
        item = self.tree.itemAt(point)
        if item is None:
            return
        self.tree.setCurrentItem(item)
        menu = self.menu_for_item(item)
        menu.exec_(self.tree.viewport().mapToGlobal(point))

    def menu_for_item(self, item):
        from PySide import QtWidgets

        data = item.data(0, 0x0100)
        menu = QtWidgets.QMenu(self.tree)
        menu.setObjectName("ModernChromeBrowserMenu")
        if not isinstance(data, dict):
            return menu
        doc, obj = self._resolve(data)
        kind = data.get("kind")

        def add(label, handler=None, enabled=True, reason=""):
            action = menu.addAction(label)
            action.setEnabled(bool(enabled))
            if reason:
                action.setToolTip(reason)
            if handler is not None and enabled:
                action.triggered.connect(
                    lambda _checked=False, h=handler: h())
            return action

        if kind in ("settings", "units", "design_type"):
            def open_preferences():
                import FreeCADGui as Gui

                Gui.runCommand("Std_DlgPreferences")

            add("Open preferences...", open_preferences)
            return menu
        if kind == "named_views":
            add("Save current view...",
                lambda: self._ask_save_view(data.get("doc")))
            return menu
        if kind in ("standard_view", "saved_view"):
            add("Go to view",
                lambda: self.go_to_view(data.get("doc"), kind,
                                        data.get("view")))
            if kind == "saved_view":
                add("Save current view...",
                    lambda: self._ask_save_view(data.get("doc")))
                add("Rename", lambda: self.tree.editItem(item, 0))
                add("Delete view",
                    lambda: self.delete_saved_view(
                        data.get("doc"), data.get("view")))
            else:
                add("Rename", enabled=False,
                    reason="Standard views keep their names. "
                           "Save the current view to name "
                           "your own.")
                add("Delete view", enabled=False,
                    reason="Standard views cannot be deleted.")
            return menu
        if kind in ("root", "folder"):
            add("Show all", lambda: self.show_all(doc))
            if kind == "root":
                add("Save current view...",
                    lambda: self._ask_save_view(data.get("doc")))
            return menu
        if kind == "relationships":
            joints = _assembly_joint_objects(obj) \
                if obj is not None else []
            shown = bool(joints) and all(
                _object_visible(j) for j in joints)
            add("Hide joint origins" if shown
                else "Show joint origins",
                lambda: self.toggle_visibility(item),
                enabled=bool(joints),
                reason="" if joints else
                "No joints yet \u2014 make a joint first.")
            add("Joint...", lambda: _run_ribbon_command(
                "Modern_AssemblyJoint"))
            add("Drive Joints...",
                lambda: _run_ribbon_command(
                    "Modern_AssemblyDrive"))
            return menu
        if obj is None:
            return menu
        visible = _eye_visible(obj)
        add("Hide" if visible else "Show",
            lambda: self.toggle_visibility(item))
        if doc.Name in self._isolated:
            add("Show all again", lambda: self.show_all(doc))
        else:
            add("Isolate", lambda: self.isolate_object(doc, obj))
        if kind in ("body", "component", "assembly",
                    "instance"):
            add("Make active",
                lambda: self.make_active(doc, obj))
        else:
            add("Make active", enabled=False,
                reason="Only a body or component can be "
                       "active.")
        if kind == "joint":
            add("Edit joint...",
                lambda: self.edit_joint(doc, obj))
            joint_type = getattr(obj, "JointType", "")
            if data.get("joint_kind") == "joint" \
                    and joint_type in ("Revolute", "Slider",
                                       "Cylindrical"):
                add("Drive joint...",
                    lambda: self.drive_joint(doc, obj))
            else:
                add("Drive joint...", enabled=False,
                    reason="Only Revolute, Slider and "
                           "Cylindrical joints can be "
                           "driven by number.")
            add("Show Joint Origins",
                lambda: toggle_joint_origins(doc=doc))
        if kind in ("assembly", "instance"):
            add("Insert Component...",
                lambda: _run_ribbon_command(
                    "Modern_AssemblyInsert"))
            add("New Component...",
                lambda: _run_ribbon_command(
                    "Modern_AssemblyNewComponent"))
            add("Joint...", lambda: _run_ribbon_command(
                "Modern_AssemblyJoint"))
            add("Show Joint Origins",
                lambda: toggle_joint_origins(doc=doc))
        if kind in ("origin", "origin_feature"):
            add("Rename", enabled=False,
                reason="Origin planes and axes keep their "
                       "standard names.")
        elif data.get("shared"):
            add("Rename", enabled=False,
                reason="This is the shared definition every "
                       "instance uses. Make the component "
                       "active to edit it.")
        elif kind in ("instance", "joint"):
            # The row label carries the instance number /
            # joint type, so rename asks for the plain name.
            add("Rename",
                lambda: self._ask_rename(doc, obj))
        else:
            add("Rename", lambda: self.tree.editItem(item, 0))
        parent = doc.getObject(data.get("parent", "")) \
            if data.get("parent") else None
        if kind in ("assembly", "instance", "joint") \
                or data.get("shared"):
            reason = ("Components and relationships stay "
                      "in the order they were added. Drag "
                      "features inside a body to reorder "
                      "them.")
            add("Move up", enabled=False, reason=reason)
            add("Move down", enabled=False, reason=reason)
        elif parent is not None:
            add("Move up",
                lambda: self.move_object_by(doc, obj, parent, -1))
            add("Move down",
                lambda: self.move_object_by(doc, obj, parent, 1))
        else:
            reason = ("Bodies and components stay in the "
                      "order they were created. Drag "
                      "features inside a body to reorder "
                      "them.")
            add("Move up", enabled=False, reason=reason)
            add("Move down", enabled=False, reason=reason)
        menu.addSeparator()
        if kind in ("origin", "origin_feature"):
            add("Delete", enabled=False,
                reason="The origin cannot be deleted.")
        elif data.get("shared"):
            add("Delete", enabled=False,
                reason="This is the shared definition every "
                       "instance uses, so it cannot be "
                       "deleted from one instance. Delete "
                       "the instance instead.")
        else:
            add("Delete", lambda: self.delete_object(doc, obj))
        return menu

    def _ask_save_view(self, doc_name):
        from PySide import QtWidgets

        name, ok = QtWidgets.QInputDialog.getText(
            self.widget, "Save current view",
            "Name for this view:")
        if ok:
            self.save_named_view(doc_name, name)


def _ensure_browser_dock(mw):
    global _BROWSER
    from PySide import QtCore, QtWidgets

    dock = mw.findChild(QtWidgets.QDockWidget,
                        BROWSER_DOCK_OBJECT_NAME)
    if dock is None:
        _BROWSER = _Browser(mw)
        dock = QtWidgets.QDockWidget(BROWSER_DOCK_TITLE, mw)
        dock.setObjectName(BROWSER_DOCK_OBJECT_NAME)
        dock.setWidget(_BROWSER.widget)
        dock.setAllowedAreas(
            QtCore.Qt.LeftDockWidgetArea
            | QtCore.Qt.RightDockWidgetArea)
        dock.setTitleBarWidget(QtWidgets.QWidget(dock))
        mw.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dock)
    else:
        if _BROWSER is not None:
            _BROWSER.refresh()
    return dock


def browser_widget():
    return _BROWSER

# ---------------------------------------------------------------------------
# View cube and navigation bar (UI-5, switch
# ``modern_chrome_viewcube``, default ON): a drawn-by-us cube
# at the top right of the canvas with labelled faces and a
# coloured axis triad, and a floating navigation pill at the
# bottom centre.  Clicking a cube face, edge or corner snaps
# the camera to that view; dragging the cube orbits; the home
# button returns to the home view.  While the cube is on, the
# canvas's own navigation cube is hidden (its earlier state
# is remembered per view and restored exactly when the
# switch or the chrome goes off), so there are never two
# cubes.  OFF is the UI-4 window exactly: no cube, no pill,
# and the honest placeholder label back in the ribbon.
# ---------------------------------------------------------------------------

# (label, outward normal) for the six faces.  Front faces
# the viewer standing at negative Y, as the standard front
# view does; Right is positive X.
_CUBE_FACES = (
    ("TOP", (0, 0, 1)),
    ("BOTTOM", (0, 0, -1)),
    ("FRONT", (0, -1, 0)),
    ("BACK", (0, 1, 0)),
    ("RIGHT", (1, 0, 0)),
    ("LEFT", (-1, 0, 0)),
)
_FACE_CORNERS = {
    (0, 0, 1): ((1, 1, 1), (1, -1, 1), (-1, -1, 1),
                (-1, 1, 1)),
    (0, 0, -1): ((1, -1, -1), (1, 1, -1), (-1, 1, -1),
                 (-1, -1, -1)),
    (0, -1, 0): ((1, -1, 1), (1, -1, -1), (-1, -1, -1),
                 (-1, -1, 1)),
    (0, 1, 0): ((-1, 1, 1), (-1, 1, -1), (1, 1, -1),
                (1, 1, 1)),
    (1, 0, 0): ((1, 1, 1), (1, 1, -1), (1, -1, -1),
                (1, -1, 1)),
    (-1, 0, 0): ((-1, -1, 1), (-1, -1, -1), (-1, 1, -1),
                 (-1, 1, 1)),
}
_NAV_BUTTONS = (
    ("Orbit", "ModernChromeNavOrbit",
     "Orbit the view: turn it left, right, up or down. "
     "You can also drag the view cube."),
    ("Fit", "ModernChromeNavFit",
     "Fit everything in the view."),
    ("Pan", "ModernChromeNavPan",
     "Pan the view: slide it left, right, up or down."),
    ("Zoom", "ModernChromeNavZoom",
     "Zoom in or out, or fit everything in the view."),
    ("Display", "ModernChromeNavDisplay",
     "Display settings: how solid the model looks, "
     "lighting, and perspective or flat projection."),
    ("Views", "ModernChromeNavViews",
     "Go to a standard view or a view you saved."),
    ("Grid", "ModernChromeNavGrid",
     "Grid and snaps."),
    ("Windows", "ModernChromeNavWindows",
     "View windows."),
)


def _active_view():
    try:
        import FreeCADGui as Gui

        if Gui.ActiveDocument is None:
            return None
        return Gui.ActiveDocument.ActiveView
    except Exception:
        return None


def _view_basis(view):
    """(direction, up, right) of the camera, normalised."""
    direction = view.getViewDirection()
    up = view.getUpDirection()
    direction.normalize()
    up.normalize()
    right = direction.cross(up)
    right.normalize()
    return direction, up, right


def _model_centre_and_size():
    """Centre and diagonal of the visible model, for keeping
    it framed when the camera snaps around it."""
    centre = None
    diagonal = 0.0
    doc = App.ActiveDocument
    if doc is not None:
        low = None
        high = None
        for obj in doc.Objects:
            try:
                if not obj.ViewObject.Visibility:
                    continue
                box = obj.Shape.BoundBox
            except Exception:
                continue
            # Origin planes report an endless box; only
            # finite solids frame the model.
            if (box is None or not obj.Shape.Solids
                    or box.DiagonalLength <= 0
                    or box.DiagonalLength > 1e7):
                continue
            if low is None:
                low = App.Vector(box.XMin, box.YMin, box.ZMin)
                high = App.Vector(box.XMax, box.YMax, box.ZMax)
            else:
                low = App.Vector(min(low.x, box.XMin),
                                 min(low.y, box.YMin),
                                 min(low.z, box.ZMin))
                high = App.Vector(max(high.x, box.XMax),
                                  max(high.y, box.YMax),
                                  max(high.z, box.ZMax))
        if low is not None:
            centre = low.add(high).multiply(0.5)
            diagonal = high.sub(low).Length
    return centre, diagonal


def snap_to_direction(target):
    """Point the camera at the model from the ``target``
    side (a face, edge or corner direction): the view
    direction becomes the exact opposite, up stays as
    upright as that allows, and the model stays framed at
    the same zoom.  Returns the new view direction."""
    view = _active_view()
    if view is None:
        return None
    import re

    back = App.Vector(*target)
    back.normalize()
    direction = back.negative()
    up_hint = (App.Vector(0, 1, 0) if abs(direction.z) > 0.9
               else App.Vector(0, 0, 1))
    right = up_hint.cross(back)
    right.normalize()
    up = back.cross(right)
    up.normalize()
    rotation = App.Rotation(right, up, back)
    centre, diagonal = _model_centre_and_size()
    camera = view.getCamera()
    height_match = re.search(r"\bheight ([-\d.eE+]+)", camera)
    height = (float(height_match.group(1))
              if height_match else 0.0)
    if centre is None:
        focal_match = re.search(
            r"focalDistance ([-\d.eE+]+)", camera)
        focal = (float(focal_match.group(1))
                 if focal_match else 10.0)
        old_direction = view.getViewDirection()
        old_direction.normalize()
        centre = view.viewPosition().Base.add(
            old_direction.multiply(max(focal, 1.0)))
    distance = max(height, diagonal, 10.0)
    position = centre.add(back.multiply(distance))
    animated = True
    try:
        animated = bool(view.isAnimationEnabled())
        view.stopAnimating()
        view.setAnimationEnabled(False)
    except Exception:
        pass
    try:
        view.viewPosition(
            App.Placement(position, rotation), 0)
    finally:
        try:
            view.setAnimationEnabled(animated)
        except Exception:
            pass
    return view.getViewDirection()


def orbit_view(yaw_degrees, pitch_degrees):
    """Turn the camera around the model: yaw about the
    screen-up axis, pitch about the screen-right axis."""
    view = _active_view()
    if view is None:
        return None
    _direction, up, right = _view_basis(view)
    rotation = App.Rotation(up, yaw_degrees).multiply(
        App.Rotation(right, pitch_degrees))
    animated = True
    try:
        animated = bool(view.isAnimationEnabled())
        view.stopAnimating()
        view.setAnimationEnabled(False)
    except Exception:
        pass
    try:
        centre, _diagonal = _model_centre_and_size()
        if _ORBIT_CENTRE is not None:
            # UI-7: a centre set from the marking menu wins
            # over the model middle for our orbit paths.
            centre = App.Vector(*_ORBIT_CENTRE)
        placement = view.viewPosition()
        if centre is not None:
            offset = placement.Base.sub(centre)
            position = centre.add(rotation.multVec(offset))
        else:
            position = placement.Base
        view.viewPosition(App.Placement(
            position,
            rotation.multiply(view.getCameraOrientation())), 0)
    finally:
        try:
            view.setAnimationEnabled(animated)
        except Exception:
            pass
    return view.getViewDirection()


def pan_view(right_steps, up_steps):
    """Slide the camera sideways/up by a share of the view
    height, keeping its direction."""
    view = _active_view()
    if view is None:
        return None
    import re

    _direction, up, right = _view_basis(view)
    camera = view.getCamera()
    height_match = re.search(r"\bheight ([-\d.eE+]+)", camera)
    step = (float(height_match.group(1)) * 0.25
            if height_match else 10.0)
    placement = view.viewPosition()
    moved = placement.Base.add(
        right.multiply(right_steps * step)).add(
            up.multiply(up_steps * step))
    animated = True
    try:
        animated = bool(view.isAnimationEnabled())
        view.stopAnimating()
        view.setAnimationEnabled(False)
    except Exception:
        pass
    try:
        view.viewPosition(
            App.Placement(moved, placement.Rotation), 0)
    finally:
        try:
            view.setAnimationEnabled(animated)
        except Exception:
            pass
    return view.viewPosition().Base


def _saved_views_for(doc):
    import json

    try:
        raw = (doc.Meta or {}).get("ModernNamedViews", "")
        views = json.loads(raw) if raw else {}
        if isinstance(views, dict):
            return dict((str(k), str(v))
                        for k, v in views.items())
    except Exception:
        pass
    return {}


def sketch_plane_label(normal):
    """Facing-plane label for a sketch normal (UI-6 cube
    flattening): the standard face the normal points at
    (TOP / FRONT / RIGHT / ...), or "SKETCH" when the plane
    is angled and no standard face is honest.  Pure."""
    length = sum(float(v) * float(v) for v in normal) ** 0.5
    if length <= 0:
        return "SKETCH"
    unit = tuple(float(v) / length for v in normal)
    best_label = "SKETCH"
    best_dot = 0.9
    for label, face_normal in _CUBE_FACES:
        dot = sum(unit[i] * face_normal[i] for i in range(3))
        if dot > best_dot:
            best_dot = dot
            best_label = label
    return best_label


def _sketch_plane(sketch):
    """(label, normal tuple) for the sketch plane, from its
    placement rotation applied to the local Z axis."""
    try:
        normal = sketch.Placement.Rotation.multVec(
            App.Vector(0, 0, 1))
        normal.normalize()
        target = (normal.x, normal.y, normal.z)
    except Exception:
        target = (0, 0, 1)
    return sketch_plane_label(target), target


def _make_cube_widget(owner):
    """The cube itself: a small drawn widget.  Faces are
    projected from the live camera basis, so the cube turns
    as the view turns; the nearest corner or edge wins a
    click over the face under it."""
    from PySide import QtCore, QtGui, QtWidgets

    class Cube(QtWidgets.QWidget):
        SIZE = 136
        CENTRE = (68, 64)
        SCALE = 36

        def __init__(self, parent):
            QtWidgets.QWidget.__init__(self, parent)
            self.setObjectName("ModernChromeViewCubeCanvas")
            self.setFixedSize(self.SIZE, self.SIZE + 22)
            self.setToolTip(
                "View cube: click a face, edge or corner to "
                "snap to that view. Drag to orbit.")
            self._press = None
            self._dragged = False
            self.flat_label = None
            self.flat_normal = None
            home = QtWidgets.QToolButton(self)
            home.setObjectName("ModernChromeCubeHome")
            home.setText("Home")
            home.setToolTip(
                "Home view: the usual corner view of the "
                "model.")
            home.setGeometry(44, self.SIZE - 2, 48, 22)
            home.clicked.connect(
                lambda _c=False: owner.go_home())
            self.home_button = home

        def _project(self, point, right, up):
            x = (self.CENTRE[0] + self.SCALE * (
                point[0] * right.x + point[1] * right.y
                + point[2] * right.z))
            y = (self.CENTRE[1] - self.SCALE * (
                point[0] * up.x + point[1] * up.y
                + point[2] * up.z))
            return QtCore.QPointF(x, y)

        def _geometry(self):
            """Visible faces with projected corners, plus
            every projected corner and edge midpoint."""
            view = _active_view()
            if view is None:
                return [], {}, {}
            direction, up, right = _view_basis(view)
            faces = []
            corners = {}
            edges = {}
            for label, normal in _CUBE_FACES:
                facing = -(normal[0] * direction.x
                           + normal[1] * direction.y
                           + normal[2] * direction.z)
                points = [self._project(corner, right, up)
                          for corner in _FACE_CORNERS[normal]]
                for corner, point in zip(
                        _FACE_CORNERS[normal], points):
                    corners[corner] = point
                count = len(points)
                for index in range(count):
                    a = _FACE_CORNERS[normal][index]
                    b = _FACE_CORNERS[normal][
                        (index + 1) % count]
                    key = tuple(sorted((a, b)))
                    mid = tuple((a[i] + b[i]) / 2.0
                                for i in range(3))
                    edges[key] = (mid, self._project(
                        mid, right, up),
                        points[index],
                        points[(index + 1) % count])
                if facing > 0.02:
                    centre = self._project(normal, right, up)
                    faces.append((facing, label, normal,
                                  points, centre))
            faces.sort(key=lambda item: item[0])
            return faces, corners, edges

        def set_flat(self, label, normal):
            """UI-6: flatten to the facing plane label while
            sketching (label None restores the cube)."""
            if label == self.flat_label:
                return
            self.flat_label = label
            self.flat_normal = normal
            if label is not None:
                self.setToolTip(
                    "Sketch view (%s): click to look "
                    "straight at the sketch plane." % label)
            else:
                self.setToolTip(
                    "View cube: click a face, edge or "
                    "corner to snap to that view. Drag to "
                    "orbit.")
            self.update()

        def visible_face_labels(self):
            if self.flat_label is not None:
                return [self.flat_label]
            return [label for _f, label, _n, _p, _c
                    in self._geometry()[0]]

        def paintEvent(self, _event):
            if self.flat_label is not None:
                painter = QtGui.QPainter(self)
                painter.setRenderHint(
                    QtGui.QPainter.Antialiasing)
                rect = QtCore.QRectF(28, 18, 80, 80)
                painter.setBrush(QtGui.QColor(232, 232, 224))
                painter.setPen(QtGui.QPen(
                    QtGui.QColor(90, 90, 90), 1.4))
                painter.drawRoundedRect(rect, 8, 8)
                font = painter.font()
                font.setBold(True)
                font.setPointSize(13)
                painter.setFont(font)
                painter.setPen(QtGui.QColor(40, 40, 40))
                painter.drawText(rect, QtCore.Qt.AlignCenter,
                                 self.flat_label)
                painter.end()
                return
            faces, _corners, _edges = self._geometry()
            painter = QtGui.QPainter(self)
            painter.setRenderHint(QtGui.QPainter.Antialiasing)
            for facing, label, _normal, points, centre \
                    in faces:
                shade = int(205 + 45 * min(facing, 1.0))
                painter.setBrush(QtGui.QColor(
                    shade, shade, shade - 8))
                painter.setPen(QtGui.QPen(
                    QtGui.QColor(90, 90, 90), 1.2))
                painter.drawPolygon(QtGui.QPolygonF(points))
                if facing > 0.25:
                    font = painter.font()
                    font.setBold(True)
                    font.setPointSize(8)
                    painter.setFont(font)
                    painter.setPen(QtGui.QColor(40, 40, 40))
                    painter.drawText(
                        QtCore.QRectF(centre.x() - 30,
                                      centre.y() - 8, 60, 16),
                        QtCore.Qt.AlignCenter, label)
            # Axis triad at the lower left, same basis.
            view = _active_view()
            if view is not None:
                _direction, up, right = _view_basis(view)
                origin = QtCore.QPointF(22, self.SIZE - 20)
                axes = (("X", (1, 0, 0),
                         QtGui.QColor(200, 40, 40)),
                        ("Y", (0, 1, 0),
                         QtGui.QColor(40, 160, 40)),
                        ("Z", (0, 0, 1),
                         QtGui.QColor(40, 80, 200)))
                font = painter.font()
                font.setBold(True)
                font.setPointSize(8)
                painter.setFont(font)
                for name, axis, colour in axes:
                    tip = QtCore.QPointF(
                        origin.x() + 19 * (
                            axis[0] * right.x
                            + axis[1] * right.y
                            + axis[2] * right.z),
                        origin.y() - 19 * (
                            axis[0] * up.x + axis[1] * up.y
                            + axis[2] * up.z))
                    painter.setPen(QtGui.QPen(colour, 2))
                    painter.drawLine(origin, tip)
                    painter.drawText(
                        QtCore.QRectF(tip.x() - 6, tip.y() - 7,
                                      12, 14),
                        QtCore.Qt.AlignCenter, name)
            painter.end()

        def pick(self, pos):
            """What a click at ``pos`` means: ("corner",
            target), ("edge", target), ("face", target)
            or None.  Corners and edges win over faces."""
            if self.flat_label is not None:
                point = QtCore.QPointF(pos)
                rect = QtCore.QRectF(28, 18, 80, 80)
                if rect.contains(point):
                    return "face", self.flat_normal
                return None
            faces, corners, edges = self._geometry()
            point = QtCore.QPointF(pos)
            for _facing, _label, normal, _points, centre \
                    in faces:
                if (centre - point).manhattanLength() <= 9:
                    return "face", normal
            best = None
            for corner, projected in corners.items():
                dist = (projected - point).manhattanLength()
                if dist <= 13 and (best is None
                                   or dist < best[0]):
                    best = (dist, "corner", corner)
            if best is not None:
                return best[1], best[2]

            def segment_distance(a, b):
                abx = b.x() - a.x()
                aby = b.y() - a.y()
                length2 = abx * abx + aby * aby
                if length2 == 0:
                    t = 0.0
                else:
                    t = max(0.0, min(1.0, (
                        (point.x() - a.x()) * abx
                        + (point.y() - a.y()) * aby)
                        / length2))
                dx = point.x() - (a.x() + t * abx)
                dy = point.y() - (a.y() + t * aby)
                return (dx * dx + dy * dy) ** 0.5

            best = None
            for _key, (mid, _mp, a, b) in edges.items():
                dist = segment_distance(a, b)
                if dist <= 7 and (best is None
                                  or dist < best[0]):
                    best = (dist, "edge", mid)
            if best is not None:
                return best[1], best[2]
            for _facing, _label, normal, points, _c in faces:
                if QtGui.QPolygonF(points).containsPoint(
                        point, QtCore.Qt.OddEvenFill):
                    return "face", normal
            return None

        def mousePressEvent(self, event):
            self._press = event.position().toPoint() \
                if hasattr(event, "position") else event.pos()
            self._dragged = False

        def mouseMoveEvent(self, event):
            if self._press is None:
                return
            if self.flat_label is not None:
                # Flat in sketch edit: click looks face-on;
                # orbiting stays on the navigation bar.  A
                # drag still counts as a drag, so releasing
                # it does not snap.
                pos = event.position().toPoint() \
                    if hasattr(event, "position") \
                    else event.pos()
                if abs(pos.x() - self._press.x()) \
                        + abs(pos.y() - self._press.y()) >= 4:
                    self._dragged = True
                return
            pos = event.position().toPoint() \
                if hasattr(event, "position") else event.pos()
            dx = pos.x() - self._press.x()
            dy = pos.y() - self._press.y()
            if abs(dx) + abs(dy) < 4 and not self._dragged:
                return
            self._dragged = True
            orbit_view(-dx * 0.6, -dy * 0.6)
            self._press = pos
            self.update()

        def mouseReleaseEvent(self, event):
            pos = event.position().toPoint() \
                if hasattr(event, "position") else event.pos()
            was_drag = self._dragged
            self._press = None
            self._dragged = False
            if was_drag:
                return
            picked = self.pick(pos)
            if picked is not None:
                snap_to_direction(picked[1])
                self.update()

    return Cube


class _ViewCubeNav(object):
    """Cube + navigation pill overlaid on the canvas area,
    plus hiding the canvas's own cube while ours is up."""

    def __init__(self, mw):
        from PySide import QtCore, QtWidgets

        self.mw = mw
        self._stock_cube_state = {}   # id(view) -> (view, was)
        self._last_direction = None
        mdi = mw.centralWidget()
        self.mdi = mdi
        cube_class = _make_cube_widget(self)
        self.cube = cube_class(mdi)
        self.cube.hide()
        self.pill = QtWidgets.QWidget(mdi)
        self.pill.setObjectName("ModernChromeNavBar")
        self.pill.setStyleSheet(
            "QWidget#ModernChromeNavBar {"
            " background: rgba(245,245,245,235);"
            " border: 1px solid #999; border-radius: 16px; }")
        layout = QtWidgets.QHBoxLayout(self.pill)
        layout.setContentsMargins(8, 3, 8, 3)
        layout.setSpacing(2)
        self.buttons = {}
        self.menus = {}
        for label, name, tooltip in _NAV_BUTTONS:
            button = QtWidgets.QToolButton(self.pill)
            button.setObjectName(name)
            button.setText(label + (
                " \u25be" if label != "Fit" else ""))
            button.setToolTip(tooltip)
            button.setMinimumWidth(0)
            layout.addWidget(button)
            self.buttons[label] = button
        self._build_menus()
        self.pill.hide()
        self._timer = QtCore.QTimer(mw)
        self._timer.setInterval(250)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    # -- menus ---------------------------------------------------

    def _menu_for(self, label):
        from PySide import QtWidgets

        menu = QtWidgets.QMenu(self.pill)
        menu.setObjectName(
            "ModernChromeNavMenu_" + label.replace(" ", ""))
        menu.setToolTipsVisible(True)
        self.menus[label] = menu
        button = self.buttons[label]
        button.clicked.connect(
            lambda _c=False, m=menu, b=button:
                m.popup(b.mapToGlobal(
                    b.rect().bottomLeft())))
        return menu

    @staticmethod
    def _add(menu, text, handler=None, reason=None,
             checked=None):
        action = menu.addAction(text)
        action.setObjectName(
            "ModernChromeNavAction_"
            + text.replace(" ", "").replace(".", "")
            .replace("/", ""))
        if checked is not None:
            action.setCheckable(True)
            action.setChecked(bool(checked))
        if reason is not None:
            action.setEnabled(False)
            action.setToolTip(reason)
        elif handler is not None:
            action.triggered.connect(
                lambda _c=False, h=handler: h())
        return action

    def _build_menus(self):
        orbit = self._menu_for("Orbit")
        self._add(orbit, "Orbit left",
                  lambda: orbit_view(20, 0))
        self._add(orbit, "Orbit right",
                  lambda: orbit_view(-20, 0))
        self._add(orbit, "Orbit up",
                  lambda: orbit_view(0, 20))
        self._add(orbit, "Orbit down",
                  lambda: orbit_view(0, -20))
        self.buttons["Fit"].clicked.connect(
            lambda _c=False: self.fit())
        pan = self._menu_for("Pan")
        self._add(pan, "Pan left", lambda: pan_view(-1, 0))
        self._add(pan, "Pan right", lambda: pan_view(1, 0))
        self._add(pan, "Pan up", lambda: pan_view(0, 1))
        self._add(pan, "Pan down", lambda: pan_view(0, -1))
        zoom = self._menu_for("Zoom")
        self._add(zoom, "Zoom in", lambda: self.zoom(True))
        self._add(zoom, "Zoom out", lambda: self.zoom(False))
        self._add(zoom, "Fit everything", self.fit)
        display = self._menu_for("Display")
        display.aboutToShow.connect(
            lambda: self._rebuild_display_menu(display))
        views = self._menu_for("Views")
        views.aboutToShow.connect(
            lambda: self._rebuild_views_menu(views))
        grid = self._menu_for("Grid")
        self._add(
            grid, "Grid and snaps",
            reason="Grid and snaps live inside a sketch: "
                   "open a sketch and use its palette. "
                   "There is no grid over the whole model "
                   "yet.")
        windows = self._menu_for("Windows")
        self._add(
            windows, "Split view windows",
            reason="Split view windows are not available "
                   "yet. Each document has one view window; "
                   "use the document tabs to switch.")

    def _rebuild_display_menu(self, menu):
        menu.clear()
        view = _active_view()
        doc = App.ActiveDocument
        current_style = None
        current_lighting = None
        if doc is not None:
            for obj in doc.Objects:
                try:
                    current_style = obj.ViewObject.DisplayMode
                    current_lighting = obj.ViewObject.Lighting
                    break
                except Exception:
                    continue
        styles = (("Shaded with edges", "Flat Lines"),
                  ("Shaded", "Shaded"),
                  ("Wireframe", "Wireframe"),
                  ("Points", "Points"))
        for label, mode in styles:
            self._add(
                menu, label,
                lambda m=mode: self.set_display_mode(m),
                checked=(current_style == mode))
        menu.addSeparator()
        for label, value in (("Lighting from one side",
                              "One side"),
                             ("Lighting from both sides",
                              "Two side")):
            self._add(
                menu, label,
                lambda v=value: self.set_lighting(v),
                checked=(current_lighting == value))
        self._add(
            menu, "Environment lighting",
            reason="Environment lighting is not available "
                   "yet. One-side and both-sides lighting "
                   "above are what the model supports.")
        menu.addSeparator()
        camera_type = None
        if view is not None:
            try:
                camera_type = view.getCameraType()
            except Exception:
                camera_type = None
        self._add(menu, "Perspective",
                  lambda: self.set_camera_type("Perspective"),
                  checked=(camera_type == "Perspective"))
        self._add(menu, "Flat projection",
                  lambda: self.set_camera_type("Orthographic"),
                  checked=(camera_type == "Orthographic"))

    def _rebuild_views_menu(self, menu):
        menu.clear()
        for label, method in _STANDARD_VIEWS:
            self._add(menu, label,
                      lambda m=method: self.go_standard(m))
        doc = App.ActiveDocument
        saved = _saved_views_for(doc) if doc is not None \
            else {}
        if saved:
            menu.addSeparator()
            for name in sorted(saved):
                self._add(
                    menu, name,
                    lambda n=name: self.go_saved(n))
        menu.addSeparator()
        self._add(menu, "Save current view...",
                  self.save_current_view)

    # -- actions ---------------------------------------------------

    def go_home(self):
        self.go_standard("viewIsometric")

    def go_standard(self, method):
        view = _active_view()
        if view is not None:
            getattr(view, method)()

    def go_saved(self, name):
        view = _active_view()
        doc = App.ActiveDocument
        if view is None or doc is None:
            return
        camera = _saved_views_for(doc).get(name)
        if camera:
            view.setCamera(camera)

    def save_current_view(self):
        from PySide import QtWidgets

        view = _active_view()
        doc = App.ActiveDocument
        if view is None or doc is None:
            return
        name, ok = QtWidgets.QInputDialog.getText(
            self.pill, "Save current view",
            "Name for this view:")
        if ok and name.strip():
            self.store_saved_view(name.strip())

    def store_saved_view(self, name):
        import json

        view = _active_view()
        doc = App.ActiveDocument
        if view is None or doc is None:
            return False
        views = _saved_views_for(doc)
        views[name] = view.getCamera()
        meta = dict(doc.Meta or {})
        meta["ModernNamedViews"] = json.dumps(views)
        doc.Meta = meta
        return True

    def fit(self):
        view = _active_view()
        if view is not None:
            view.fitAll()

    def zoom(self, zoom_in):
        view = _active_view()
        if view is not None:
            if zoom_in:
                view.zoomIn()
            else:
                view.zoomOut()

    def set_display_mode(self, mode):
        doc = App.ActiveDocument
        if doc is None:
            return
        for obj in doc.Objects:
            try:
                if mode in obj.ViewObject \
                        .getEnumerationsOfProperty(
                            "DisplayMode"):
                    obj.ViewObject.DisplayMode = mode
            except Exception:
                continue

    def set_lighting(self, value):
        doc = App.ActiveDocument
        if doc is None:
            return
        for obj in doc.Objects:
            try:
                if value in obj.ViewObject \
                        .getEnumerationsOfProperty("Lighting"):
                    obj.ViewObject.Lighting = value
            except Exception:
                continue

    def set_camera_type(self, camera_type):
        view = _active_view()
        if view is not None:
            view.setCameraType(camera_type)

    # -- canvas cube hiding / restore ----------------------------

    def _hide_canvas_cube(self, view):
        try:
            viewer = view.getViewer()
            if id(view) not in self._stock_cube_state:
                self._stock_cube_state[id(view)] = (
                    view, bool(viewer.isEnabledNaviCube()))
            if viewer.isEnabledNaviCube():
                viewer.setEnabledNaviCube(False)
        except Exception:
            pass

    def restore_canvas_cubes(self):
        for view, was_enabled in list(
                self._stock_cube_state.values()):
            try:
                view.getViewer().setEnabledNaviCube(
                    bool(was_enabled))
            except Exception:
                continue
        self._stock_cube_state = {}

    def canvas_cube_state(self):
        return dict((key, was) for key, (_v, was)
                    in self._stock_cube_state.items())

    # -- placement -------------------------------------------------

    def _canvas_rect(self):
        """Active view window rectangle in canvas-area
        coordinates, or None when no document view shows."""
        from PySide import QtWidgets

        if not isinstance(self.mdi, QtWidgets.QMdiArea):
            return None
        sub = self.mdi.activeSubWindow()
        if sub is None or not sub.isVisible():
            return None
        return sub.geometry()

    def refresh(self):
        active = (chrome_is_applied()
                  and viewcube_enabled()
                  and _active_view() is not None)
        if not active:
            if self.cube.isVisible() or self.pill.isVisible():
                self.cube.hide()
                self.pill.hide()
                self.restore_canvas_cubes()
            return
        rect = self._canvas_rect()
        if rect is None:
            self.cube.hide()
            self.pill.hide()
            return
        # Clamp to what is actually on screen.  The canvas
        # rectangle can run past the window edge when the
        # dock layout is wider than the window (the owner's
        # cube hung off the right edge with Home clipped),
        # and an open guided panel covers the canvas right
        # edge.  The cube and pill live inside the visible
        # remainder, panel included.
        from PySide import QtCore

        visible = QtCore.QRect(
            0, 0, self.mdi.width(), self.mdi.height())
        mw_top_left = self.mdi.mapFrom(
            self.mw, QtCore.QPoint(0, 0))
        visible = visible.intersected(QtCore.QRect(
            mw_top_left, self.mw.size()))
        rect = rect.intersected(visible)
        try:
            state = panel_placement_state()
            form = form_placement_state()
            collapsed = None
            if state is not None:
                collapsed = state.get("collapsed")
            elif form is not None:
                collapsed = form.get("collapsed")
            if collapsed is not None:
                panel_rect = _panel_target_rect(
                    self.mw, bool(collapsed))
                panel_left = self.mdi.mapFrom(
                    self.mw,
                    QtCore.QPoint(panel_rect.left(), 0)).x()
                if panel_left > rect.left():
                    rect.setRight(
                        min(rect.right(), panel_left - 1))
        except Exception:
            pass
        if rect.width() < 40 or rect.height() < 40:
            self.cube.hide()
            self.pill.hide()
            return
        view = _active_view()
        self._hide_canvas_cube(view)
        sketch = (_sketch_in_edit()
                  if sketch_tab_enabled() else None)
        if sketch is not None:
            label, normal = _sketch_plane(sketch)
            self.cube.set_flat(label, normal)
        else:
            self.cube.set_flat(None, None)
        cube_x = max(rect.left() + 4,
                     rect.right() - self.cube.width() - 10)
        cube_y = max(rect.top() + 4,
                     min(rect.top() + 8,
                         rect.bottom()
                         - self.cube.height() - 4))
        self.cube.move(cube_x, cube_y)
        self.cube.show()
        self.cube.raise_()
        self.pill.adjustSize()
        pill_x = rect.left() + max(
            4, (rect.width() - self.pill.width()) // 2)
        pill_x = min(
            pill_x,
            max(rect.left() + 4,
                rect.right() - self.pill.width() - 4))
        pill_y = max(rect.top() + 4,
                     rect.bottom() - self.pill.height() - 12)
        self.pill.move(pill_x, pill_y)
        self.pill.show()
        self.pill.raise_()
        try:
            direction = view.getViewDirection()
            key = (round(direction.x, 4), round(direction.y, 4),
                   round(direction.z, 4),
                   rect.width(), rect.height(),
                   self.cube.flat_label)
        except Exception:
            key = None
        if key != self._last_direction:
            self._last_direction = key
            self.cube.update()


_NAV = None


def viewcube_nav():
    return _NAV


def refresh_viewcube_nav():
    """Apply the view-cube switch now: cube and pill up (and
    the placeholder label gone) or exactly the UI-4 window
    (placeholder back, canvas cube restored)."""
    global _NAV
    mw = _main_window()
    if mw is None:
        return False
    if _RIBBON is not None:
        _RIBBON.refresh_viewcube_placeholder()
    if chrome_is_applied() and viewcube_enabled():
        if _NAV is None:
            _NAV = _ViewCubeNav(mw)
        _NAV.refresh()
    elif _NAV is not None:
        _NAV.cube.hide()
        _NAV.pill.hide()
        _NAV.restore_canvas_cubes()
    return True


# ---------------------------------------------------------------------------
# UI-7 marking menu (switch ``modern_chrome_marking_menu``,
# default ON): right-click on the canvas opens a radial menu at
# the cursor (eight slots clockwise from the top: Repeat, Press
# Pull, Redo, Hole, Sketch, Move/Copy, Undo, Delete) with a
# linear menu below it, contextual to what is under the cursor
# or selected.  Click a slot to run it; press, drag through a
# slot and release to run it by direction; Esc or a click away
# dismisses without running anything.  The menu only ever
# intercepts right-clicks on the 3D view itself while the
# chrome is applied and this switch is on: the browser tree,
# the timeline, the ribbon and every other widget keep their
# own right-click behaviour, and with the switch or the chrome
# off no filter is installed at all, so the earlier right-click
# behaviour is restored exactly.  Every entry runs a real
# existing command or action, or is greyed with a plain-words
# reason.  The S quick bar keeps its own switch and key and
# works while this menu is open.
# ---------------------------------------------------------------------------

_MARKING = None          # live marking-menu widget wrapper
_MARKING_FILTER = None   # installed application event filter
_LAST_COMMAND = None     # (command, plain label) for Repeat
_ORBIT_CENTRE = None     # (x, y, z) set from the linear menu

# Radial slot keys clockwise from the top, with the direction
# (in screen units, y down) each slot sits in.
MARKING_SLOT_ORDER = (
    "repeat", "press_pull", "redo", "hole",
    "sketch", "move_copy", "undo", "delete",
)
_MARKING_SLOT_DIRECTIONS = {
    "repeat": (0.0, -1.0),
    "press_pull": (0.7071, -0.7071),
    "redo": (1.0, 0.0),
    "hole": (0.7071, 0.7071),
    "sketch": (0.0, 1.0),
    "move_copy": (-0.7071, 0.7071),
    "undo": (-1.0, 0.0),
    "delete": (-0.7071, -0.7071),
}

# Commands Repeat never records: undo/redo/delete and the
# view/file housekeeping commands are not tools to repeat.
_REPEAT_EXCLUDED = frozenset((
    "Std_Undo", "Std_Redo", "Std_Delete", "Std_Save",
    "Std_SaveAs", "Std_New", "Std_Open", "Std_Export",
))


def marking_menu_enabled():
    """The UI-7 D8 switch, default ON: right-click marking
    menu on the canvas.  OFF restores the UI-6 right-click
    behaviour exactly (no filter is installed)."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_marking_menu")
            ["param"], True))
    except Exception:
        return True


def set_marking_menu_enabled(enabled):
    """Persist the marking-menu switch and apply it now."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_marking_menu")
            ["param"], bool(enabled))
    except Exception:
        pass
    refresh_marking_menu()


def note_command_run(command):
    """Remember a tool command for the Repeat slot.  There is
    no application-wide last-command record to read (measured),
    so the chrome records the tools it runs itself: ribbon,
    application bar, task strip, S quick bar (through the
    strip runner) and this menu.  Only modelling tools are
    recorded, never undo/redo/delete or view housekeeping."""
    global _LAST_COMMAND
    if not command or command in _REPEAT_EXCLUDED:
        return
    if command.startswith("Std_View") \
            or command.startswith("ModernChrome"):
        return
    if not (command.startswith("Modern_")
            or command.startswith("ModernDisplay_")
            or command in ("Std_Transform", "Std_Placement")):
        return
    label = None
    entry = _Registry.command(command)
    if entry is not None:
        label = entry["label"]
    if not label:
        try:
            import FreeCADGui as Gui

            info = Gui.Command.get(command).getInfo()
            label = (info.get("menuText") or command)
            label = label.replace("&", "").rstrip(".… ")
            if label.startswith("Modern "):
                label = label[len("Modern "):]
        except Exception:
            label = command
    _LAST_COMMAND = (command, label)


def last_command():
    """(command, plain label) Repeat would run, or None."""
    return _LAST_COMMAND


def _marking_item(key, label, action, enabled=True, reason="",
                  tooltip=""):
    return {
        "key": key, "label": label, "action": action,
        "enabled": bool(enabled),
        "reason": reason if not enabled else "",
        "tooltip": tooltip or reason,
    }


def marking_context(kind, target_label="", panel_open=False,
                    undo_count=0, redo_count=0, last=None,
                    isolated=False, orbit_centre_set=False,
                    panel_ok_ready=True,
                    has_pick_point=False, target_visible=True,
                    sketch_selection=False):
    """The marking menu contents for one context, as data.

    ``kind`` is what is under the cursor or selected: "face",
    "edge", "vertex", "sketch", "body", "feature",
    "sketch_edit" or "nothing".  Returns {"kind", "slots",
    "linear"} with the eight radial slots clockwise from the
    top and the linear items below (separators carry the key
    "separator").  Pure: the gate reads the mapping table
    straight from here, and the widget renders exactly this.
    """
    panel_reason = ("Finish or cancel the open tool panel "
                    "first, then right-click again.")
    face_reason = ("Right-click a flat face of the model "
                   "first, then choose this.")
    finish_reason = ("Finish the sketch first, then "
                     "right-click the model to choose this.")
    nothing_reason = ("Nothing is selected or under the "
                      "cursor. Right-click a face, edge, "
                      "sketch or body first.")

    def tool(key, label, action, enabled, reason, tooltip=""):
        if panel_open and action not in (
                "undo", "redo"):
            return _marking_item(key, label, action, False,
                                 panel_reason)
        return _marking_item(key, label, action, enabled,
                             reason, tooltip)

    # -- radial slots -------------------------------------------
    if last:
        repeat = tool(
            "repeat", "Repeat %s" % last[1],
            ("command", last[0]), True, "",
            "Run %s again." % last[1])
    else:
        repeat = _marking_item(
            "repeat", "Repeat", None, False,
            "No tool to repeat yet. Run a tool first, then "
            "right-click to repeat it.")
    if kind in ("face", "sketch"):
        press_pull = tool(
            "press_pull", "Press Pull",
            ("command", "Modern_Extrude"), True, "",
            "Push or pull this into a solid. The panel "
            "offers join and cut, with a live preview.")
    elif kind == "sketch_edit":
        press_pull = tool("press_pull", "Press Pull", None,
                          False, finish_reason)
    elif kind in ("edge", "vertex"):
        press_pull = tool(
            "press_pull", "Press Pull", None, False,
            "Press Pull needs a face or a sketch. "
            + face_reason)
    else:
        press_pull = tool("press_pull", "Press Pull", None,
                          False, face_reason)
    redo = _marking_item(
        "redo", "Redo", ("command", "Std_Redo"),
        redo_count > 0,
        "Nothing to redo. Redo works after an undo.",
        "Redo the change you just undid.")
    if kind == "edge":
        # Edge context: the lower-right slot becomes Chamfer
        # (Fillet stays in the linear menu below).
        hole = tool(
            "hole", "Chamfer", ("command", "Modern_Chamfer"),
            True, "",
            "Chamfer this edge. The panel previews the size "
            "live.")
    elif kind in ("face", "sketch"):
        hole = tool(
            "hole", "Hole", ("command", "Modern_Hole"), True,
            "",
            "Put a hole in this face. Diameter and depth "
            "preview live in the panel.")
    elif kind == "sketch_edit":
        hole = tool("hole", "Hole", None, False,
                    finish_reason)
    elif kind == "vertex":
        hole = tool(
            "hole", "Hole", None, False,
            "Hole needs a flat face. " + face_reason)
    else:
        hole = tool("hole", "Hole", None, False, face_reason)
    if kind == "sketch_edit":
        sketch = _marking_item(
            "sketch", "Finish Sketch", ("finish_sketch",),
            True, "",
            "Finish this sketch and go back to the model.")
    elif kind == "sketch":
        sketch = tool(
            "sketch", "Edit Sketch", ("edit_sketch",), True,
            "", "Open this sketch for editing.")
    elif kind in ("edge", "vertex"):
        sketch = tool(
            "sketch", "Sketch", None, False,
            "A sketch needs a flat face or a plane. "
            + face_reason)
    else:
        sketch = tool(
            "sketch", "Sketch",
            ("command", "Modern_CreateSketch"), True, "",
            "Start a sketch on a face or plane you click.")
    if kind == "sketch_edit":
        move_copy = _marking_item(
            "move_copy", "Move/Copy",
            ("command", "Modern_SketchMove"), True, "",
            "Move sketch geometry by dragging it.")
    elif kind == "nothing":
        move_copy = tool("move_copy", "Move/Copy", None,
                         False, nothing_reason)
    else:
        move_copy = tool(
            "move_copy", "Move/Copy", ("move_copy_menu",),
            True, "",
            "Move, copy or place %s."
            % (target_label or "this"))
    undo = _marking_item(
        "undo", "Undo", ("command", "Std_Undo"),
        undo_count > 0,
        "Nothing to undo yet.",
        "Undo the last change.")
    if kind == "sketch_edit":
        delete = _marking_item(
            "delete", "Delete", ("command", "Std_Delete"),
            sketch_selection,
            "Select sketch geometry first, then Delete "
            "removes it.",
            "Delete the selected sketch geometry.")
    elif kind == "nothing":
        delete = tool("delete", "Delete", None, False,
                      nothing_reason)
    else:
        delete = tool(
            "delete", "Delete", ("delete_target",), True, "",
            "Delete %s. The delete check still runs."
            % (target_label or "this"))
    slots = [repeat, press_pull, redo, hole, sketch,
             move_copy, undo, delete]

    # -- linear menu --------------------------------------------
    if panel_open:
        ok = _marking_item(
            "ok", "OK", ("panel_ok",), panel_ok_ready,
            "The open panel is not ready yet. Pick what "
            "it asks for in the canvas, then OK will work.",
            "Confirm the open tool panel, like its OK "
            "button.")
        cancel = _marking_item(
            "cancel", "Cancel", ("panel_cancel",), True, "",
            "Cancel the open tool panel, like its Cancel "
            "button.")
    elif kind == "sketch_edit":
        ok = _marking_item(
            "ok", "OK", ("finish_sketch",), True, "",
            "Finish this sketch and go back to the model.")
        cancel = _marking_item(
            "cancel", "Cancel", ("leave_sketch",), True, "",
            "Leave the sketch without finishing it. The "
            "geometry you drew stays in the sketch.")
    else:
        ok = _marking_item(
            "ok", "OK", None, False,
            "Nothing to confirm right now. OK works while "
            "a tool panel or a sketch is open.")
        cancel = _marking_item(
            "cancel", "Cancel", None, False,
            "Nothing to cancel right now. Cancel works "
            "while a tool panel or a sketch is open.")
    linear = [ok, cancel,
              _marking_item("separator", "", None, False)]
    linear.append(_marking_item(
        "pan", "Pan", ("pan_menu",), True, "",
        "Slide the view left, right, up or down."))
    linear.append(_marking_item(
        "zoom", "Zoom", ("zoom_menu",), True, "",
        "Zoom in or out, or fit everything in the view."))
    linear.append(_marking_item(
        "orbit", "Constrained Orbit", ("orbit_menu",), True,
        "", "Turn the view left, right, up or down."))
    linear.append(_marking_item(
        "set_orbit_centre", "Set Orbit Center",
        ("set_orbit_centre",), has_pick_point,
        "Right-click on the model first, so there is a "
        "point to orbit around.",
        "Orbit around the point you right-clicked, with "
        "this menu and the navigation bar."))
    linear.append(_marking_item(
        "reset_orbit_centre", "Reset Orbit Center",
        ("reset_orbit_centre",), orbit_centre_set,
        "The orbit centre is already the middle of the "
        "model.",
        "Orbit around the middle of the model again."))
    linear.append(_marking_item("separator", "", None, False))
    if kind == "sketch_edit":
        remove = _marking_item(
            "remove", "Remove", ("command", "Std_Delete"),
            sketch_selection,
            "Select sketch geometry first, then Remove "
            "deletes it.",
            "Remove the selected sketch geometry.")
    elif kind == "nothing":
        remove = tool("remove", "Remove", None, False,
                      nothing_reason)
    else:
        remove = tool(
            "remove", "Remove", ("delete_target",), True, "",
            "Remove %s from the model. The delete check "
            "still runs." % (target_label or "this"))
    linear.append(remove)
    linear.append(_marking_item(
        "show_all", "Show All", ("show_all",), True, "",
        "Show everything that was hidden or isolated."))
    if kind not in ("nothing", "sketch_edit"):
        # Contextual extra: show/hide and isolate the thing
        # under the cursor, beside Show All / Unisolate.
        linear.append(tool(
            "show_hide",
            "Hide" if target_visible else "Show",
            ("show_hide_target",), True, "",
            "%s %s."
            % ("Hide" if target_visible else "Show",
               target_label or "this")))
        linear.append(tool(
            "isolate", "Isolate", ("isolate_target",), True,
            "",
            "Show only %s. Unisolate brings the rest back."
            % (target_label or "this")))
    linear.append(_marking_item(
        "unisolate", "Unisolate", ("show_all",), isolated,
        "Nothing is isolated right now. Isolate something "
        "first, then Unisolate brings the rest back.",
        "Bring back everything Isolate hid."))
    linear.append(_marking_item(
        "workspace", "Workspace \u25b8", ("workspace_menu",),
        True, "",
        "The Design workspace, where the modelling tabs "
        "live."))
    linear.append(_marking_item("separator", "", None, False))
    if kind in ("face", "sketch"):
        extrude = tool(
            "extrude", "Extrude",
            ("command", "Modern_Extrude"), True, "",
            "Extrude this into a solid, join or cut.")
    elif kind == "sketch_edit":
        extrude = tool("extrude", "Extrude", None, False,
                       finish_reason)
    else:
        extrude = tool("extrude", "Extrude", None, False,
                       face_reason)
    linear.append(extrude)
    if kind in ("face", "edge"):
        fillet = tool(
            "fillet", "Fillet",
            ("command", "Modern_Fillet"), True, "",
            "Round this edge, or every edge of this face. "
            "The radius previews live.")
    elif kind == "sketch_edit":
        fillet = tool("fillet", "Fillet", None, False,
                      finish_reason)
    else:
        fillet = tool(
            "fillet", "Fillet", None, False,
            "Fillet needs an edge or a face. Right-click "
            "an edge of the model first.")
    linear.append(fillet)
    linear.append(_marking_item(
        "scripts", "Scripts and Add-Ins\u2026",
        ("scripts_menu",), True, "",
        "Your macros, and the add-on manager."))
    return {"kind": kind, "slots": slots, "linear": linear}


def marking_slot_for_direction(dx, dy):
    """Slot key a flick in direction (dx, dy) picks, or None
    when the drag is too short to count as a flick.  Pure."""
    if dx * dx + dy * dy < 56 * 56:
        return None
    best = None
    best_dot = 0.0
    length = (dx * dx + dy * dy) ** 0.5
    for key in MARKING_SLOT_ORDER:
        sx, sy = _MARKING_SLOT_DIRECTIONS[key]
        dot = (dx * sx + dy * sy) / length
        if dot > best_dot:
            best_dot = dot
            best = key
    return best


def _marking_pick(view, pos):
    """What is under the cursor: (kind, object, component,
    point) from the view pick, or ("nothing", None, "",
    None).  ``pos`` is in view-widget coordinates."""
    try:
        info = view.getObjectInfo((int(pos.x()), int(pos.y())))
    except Exception:
        info = None
    if not info:
        return ("nothing", None, "", None)
    doc = App.ActiveDocument
    obj = None
    if doc is not None and info.get("Object"):
        obj = doc.getObject(info["Object"])
    component = info.get("Component") or ""
    point = None
    try:
        point = (float(info["x"]), float(info["y"]),
                 float(info["z"]))
    except Exception:
        point = None
    if obj is None:
        return ("nothing", None, "", point)
    if component.startswith("Face"):
        kind = "face"
    elif component.startswith("Edge"):
        kind = "edge"
    elif component.startswith("Vertex"):
        kind = "vertex"
    elif obj.isDerivedFrom("Sketcher::SketchObject"):
        kind = "sketch"
    elif obj.TypeId == "PartDesign::Body":
        kind = "body"
    else:
        kind = "feature"
    return (kind, obj, component, point)


def _marking_selection_context():
    """(kind, object, component) from the current selection,
    for a right-click that picked nothing itself."""
    try:
        import FreeCADGui as Gui

        selection = Gui.Selection.getSelectionEx()
    except Exception:
        return ("nothing", None, "")
    if not selection:
        return ("nothing", None, "")
    first = selection[0]
    obj = first.Object
    subs = tuple(first.SubElementNames or ())
    if subs:
        sub = subs[0]
        if sub.startswith("Face"):
            return ("face", obj, sub)
        if sub.startswith("Edge"):
            return ("edge", obj, sub)
        if sub.startswith("Vertex"):
            return ("vertex", obj, sub)
    if obj.isDerivedFrom("Sketcher::SketchObject"):
        return ("sketch", obj, "")
    if obj.TypeId == "PartDesign::Body":
        return ("body", obj, "")
    return ("feature", obj, "")


def _marking_icon_name(item):
    """Drawn-icon name for a marking-menu item (UI-9): the
    item's own plain label where one exists, else the slot
    it sits in.  Repeat shows the repeat arrows, not the
    repeated tool, so the slot reads the same every time."""
    key = item.get("key") or ""
    if key == "repeat":
        return "Repeat"
    label = (item.get("label") or "").replace("\u2026", "")
    label = label.replace(" \u25b8", "").strip()
    aliases = {
        "Workspace": "Workspace",
        "Scripts and Add-Ins": "Scripts and Add-Ins",
        "Set Orbit Center": "Constrained Orbit",
        "Reset Orbit Center": "Constrained Orbit",
    }
    return aliases.get(label, label)


class _MarkingMenu(object):
    """The radial + linear menu widget, shown at the cursor."""

    WIDTH = 380
    CENTRE = (190, 175)
    RADIUS = 122
    SLOT_W = 112
    SLOT_H = 40
    LINEAR_TOP = 322
    LINEAR_W = 252
    ITEM_H = 25

    def __init__(self, mw):
        from PySide import QtCore, QtWidgets

        self.mw = mw
        self.widget = QtWidgets.QWidget(
            None, QtCore.Qt.Tool
            | QtCore.Qt.FramelessWindowHint
            | QtCore.Qt.WindowStaysOnTopHint)
        self.widget.setObjectName("ModernChromeMarkingMenu")
        self.widget.setAttribute(
            QtCore.Qt.WA_TranslucentBackground, False)
        self.widget.setStyleSheet(
            "QWidget#ModernChromeMarkingMenu {"
            " background: rgba(248,248,248,245);"
            " border: 1px solid #999; border-radius: 14px; }"
            "QPushButton { background: white;"
            " border: 1px solid #bbb; border-radius: 10px;"
            " padding: 2px 6px; color: #222; }"
            "QPushButton:hover:enabled {"
            " background: #dceeff; border-color: #4a90d9; }"
            "QPushButton:disabled { color: #999;"
            " background: #f0f0f0; }"
            "QPushButton#ModernMarkingRepeat {"
            " border-radius: 20px; font-weight: bold; }"
            "QPushButton[linear=\"true\"] {"
            " text-align: left; border-radius: 4px;"
            " border: none; background: transparent; }"
            "QPushButton[linear=\"true\"]:hover:enabled {"
            " background: #dceeff; }"
            "QPushButton[linear=\"true\"]:disabled {"
            " background: transparent; }")
        self.slot_buttons = {}
        self.linear_buttons = {}
        self._separators = []
        self.context = None
        self.target = None        # object under cursor/selected
        self.component = ""
        self.pick_point = None
        self.press_global = None
        self._submenu = None
        self.centre_label = QtWidgets.QLabel(
            "\u2022", self.widget)
        self.centre_label.setObjectName("ModernMarkingCentre")
        self.centre_label.setAlignment(QtCore.Qt.AlignCenter)
        self.centre_label.setGeometry(
            self.CENTRE[0] - 10, self.CENTRE[1] - 10, 20, 20)
        self.context_label = QtWidgets.QLabel("", self.widget)
        self.context_label.setObjectName(
            "ModernMarkingContext")
        self.context_label.setAlignment(QtCore.Qt.AlignCenter)
        self.context_label.setStyleSheet(
            "color: #666; font-size: 11px;")
        self.context_label.setGeometry(
            40, self.CENTRE[1] + 14, self.WIDTH - 80, 18)
        self.widget.hide()

    # -- build / show -------------------------------------------

    def _clear_buttons(self):
        for button in list(self.slot_buttons.values()) \
                + list(self.linear_buttons.values()) \
                + list(self._separators):
            button.setParent(None)
            button.deleteLater()
        self.slot_buttons = {}
        self.linear_buttons = {}
        self._separators = []

    def show_at(self, global_pos, context, target, component,
                pick_point):
        from PySide import QtCore, QtGui, QtWidgets

        self._clear_buttons()
        self.context = context
        self.target = target
        self.component = component or ""
        self.pick_point = pick_point
        self.press_global = global_pos
        for item in context["slots"]:
            key = item["key"]
            button = QtWidgets.QPushButton(
                item["label"], self.widget)
            button.setObjectName(
                "ModernMarkingSlot_" + key)
            if key == "repeat":
                button.setObjectName("ModernMarkingRepeat")
            button.setToolTip(
                item["tooltip"] if item["enabled"]
                else item["reason"])
            button.setEnabled(item["enabled"])
            if icons_enabled():
                icon = _tool_icon(None, _marking_icon_name(item))
                if icon is not None:
                    button.setIcon(icon)
                    button.setIconSize(QtCore.QSize(20, 20))
            width = 190 if key == "repeat" else self.SLOT_W
            dx, dy = _MARKING_SLOT_DIRECTIONS[key]
            cx = self.CENTRE[0] + dx * self.RADIUS
            cy = self.CENTRE[1] + dy * self.RADIUS
            button.setGeometry(
                int(cx - width / 2), int(cy - self.SLOT_H / 2),
                width, self.SLOT_H)
            button.clicked.connect(
                lambda _c=False, it=item: self.invoke(it))
            button.show()
            self.slot_buttons[key] = button
        y = self.LINEAR_TOP
        x = (self.WIDTH - self.LINEAR_W) // 2
        for item in context["linear"]:
            if item["key"] == "separator":
                line = QtWidgets.QFrame(self.widget)
                line.setObjectName("ModernMarkingSeparator")
                line.setFrameShape(QtWidgets.QFrame.HLine)
                line.setGeometry(x + 8, y + 4,
                                 self.LINEAR_W - 16, 2)
                line.show()
                self._separators.append(line)
                y += 10
                continue
            button = QtWidgets.QPushButton(
                item["label"], self.widget)
            button.setObjectName(
                "ModernMarkingLinear_" + item["key"])
            button.setProperty("linear", "true")
            button.setToolTip(
                item["tooltip"] if item["enabled"]
                else item["reason"])
            button.setEnabled(item["enabled"])
            if icons_enabled():
                icon = _tool_icon(None, _marking_icon_name(item))
                if icon is not None:
                    button.setIcon(icon)
                    button.setIconSize(QtCore.QSize(16, 16))
            button.setGeometry(x, y, self.LINEAR_W,
                               self.ITEM_H)
            button.clicked.connect(
                lambda _c=False, it=item: self.invoke(it))
            button.show()
            self.linear_buttons[item["key"]] = button
            y += self.ITEM_H
        height = y + 10
        self.widget.setFixedSize(self.WIDTH, height)
        kind = context["kind"]
        target_label = (target.Label if target is not None
                        else "")
        self.context_label.setText(
            {"face": "Face of %s" % target_label,
             "edge": "Edge of %s" % target_label,
             "vertex": "Corner of %s" % target_label,
             "sketch": "Sketch %s" % target_label,
             "body": "Body %s" % target_label,
             "feature": target_label,
             "sketch_edit": "Sketch being edited",
             "nothing": "Nothing selected"}.get(kind, ""))
        # Centre the radial part on the cursor, clamped to
        # the screen the cursor is on so nothing is clipped.
        left = global_pos.x() - self.CENTRE[0]
        top = global_pos.y() - self.CENTRE[1]
        screen = QtGui.QGuiApplication.screenAt(global_pos) \
            or QtGui.QGuiApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            left = max(area.left(),
                       min(left, area.right() - self.WIDTH))
            top = max(area.top(),
                      min(top, area.bottom() - height))
        self.widget.move(left, top)
        self.widget.show()
        self.widget.raise_()
        self.widget.activateWindow()
        self.widget.setFocus()

    def hide(self):
        if self._submenu is not None:
            self._submenu.hide()
            self._submenu = None
        self.widget.hide()
        self.context = None
        self.press_global = None

    def is_visible(self):
        return self.widget.isVisible()

    def slot_item(self, key):
        if self.context is None:
            return None
        for item in self.context["slots"]:
            if item["key"] == key:
                return item
        return None

    # -- invoke ---------------------------------------------------

    def _run_command(self, command):
        import FreeCADGui as Gui

        if command == _PRESS_PULL_COMMAND:
            # Repeat Press Pull: the shared ribbon path,
            # honouring whatever face or region is selected
            # now.
            run_press_pull()
            return
        note_command_run(command)
        Gui.runCommand(command)

    def _select_target(self, whole=False):
        import FreeCADGui as Gui

        doc = App.ActiveDocument
        if doc is None or self.target is None:
            return
        Gui.Selection.clearSelection()
        if whole or not self.component:
            Gui.Selection.addSelection(
                doc.Name, self.target.Name)
        else:
            Gui.Selection.addSelection(
                doc.Name, self.target.Name, self.component)

    def _submenu_at(self, button, entries):
        """Small menu beside a slot/linear button.  Entries:
        (label, handler-or-None, reason-or-None)."""
        from PySide import QtWidgets

        menu = QtWidgets.QMenu(self.widget)
        menu.setObjectName("ModernMarkingSubmenu")
        menu.setToolTipsVisible(True)
        for label, handler, reason in entries:
            action = menu.addAction(label)
            action.setObjectName(
                "ModernMarkingSub_"
                + label.replace(" ", "").replace(".", "")
                .replace("/", ""))
            if reason is not None:
                action.setEnabled(False)
                action.setToolTip(reason)
            elif handler is not None:
                def _run(_c=False, h=handler):
                    self.hide()
                    h()
                action.triggered.connect(_run)
        self._submenu = menu
        menu.popup(button.mapToGlobal(
            button.rect().bottomLeft()))
        return menu

    def invoke(self, item):
        """Run one slot/linear item.  Submenu items keep the
        marking menu up until a submenu entry is chosen."""
        global _ORBIT_CENTRE
        if item is None or not item["enabled"]:
            return False
        action = item["action"]
        if action is None:
            return False
        kind = action[0]
        button = self.slot_buttons.get(item["key"]) \
            or self.linear_buttons.get(item["key"])
        if kind == "move_copy_menu":
            target = self.target

            def move():
                self._select_target(whole=True)
                self._run_command("Std_Transform")

            def copy():
                self._select_target(whole=True)
                self._run_command("Std_DuplicateSelection")

            def place():
                self._select_target(whole=True)
                self._run_command("Std_Placement")

            self._submenu_at(button, [
                ("Move", move, None),
                ("Copy", copy, None),
                ("Placement\u2026", place, None),
            ])
            return True
        if kind == "pan_menu":
            self._submenu_at(button, [
                ("Pan left", lambda: pan_view(-1, 0), None),
                ("Pan right", lambda: pan_view(1, 0), None),
                ("Pan up", lambda: pan_view(0, 1), None),
                ("Pan down", lambda: pan_view(0, -1), None),
            ])
            return True
        if kind == "zoom_menu":
            view = _active_view()
            self._submenu_at(button, [
                ("Zoom in",
                 lambda: view.zoomIn() if view else None,
                 None),
                ("Zoom out",
                 lambda: view.zoomOut() if view else None,
                 None),
                ("Fit everything",
                 lambda: view.fitAll() if view else None,
                 None),
            ])
            return True
        if kind == "orbit_menu":
            self._submenu_at(button, [
                ("Orbit left", lambda: orbit_view(20, 0),
                 None),
                ("Orbit right", lambda: orbit_view(-20, 0),
                 None),
                ("Orbit up", lambda: orbit_view(0, 20), None),
                ("Orbit down", lambda: orbit_view(0, -20),
                 None),
            ])
            return True
        if kind == "workspace_menu":
            entries = [("Design", lambda: None, None)]
            for name in _Ribbon.WORKSPACES[1:]:
                entries.append((
                    name, None,
                    "Only the Design workspace is "
                    "available yet."))
            self._submenu_at(button, entries)
            return True
        if kind == "scripts_menu":
            self._submenu_at(button, [
                ("Macros\u2026",
                 lambda: self._run_command("Modern_Macros"),
                 None),
                ("Add-on manager\u2026",
                 lambda: self._run_command("Std_AddonMgr"),
                 None),
            ])
            return True
        # Everything else closes the menu first, so a panel
        # the command opens is never under it.
        target = self.target
        component = self.component
        pick_point = self.pick_point
        self.hide()
        if item["key"] == "press_pull":
            # The shared Press Pull path, with the face or
            # sketch region under the cursor as the profile
            # at once (the ribbon tool honours the selection
            # the same way).
            run_press_pull(
                (target, component)
                if target is not None else None)
        elif kind == "command":
            self._run_command(action[1])
        elif kind == "finish_sketch":
            import ModernDisplaySketch as Sketch

            Sketch.finish_sketch()
        elif kind == "leave_sketch":
            import FreeCADGui as Gui

            if Gui.ActiveDocument is not None:
                Gui.ActiveDocument.resetEdit()
        elif kind == "edit_sketch":
            import FreeCADGui as Gui

            if target is not None \
                    and Gui.ActiveDocument is not None:
                Gui.ActiveDocument.setEdit(target.Name, 0)
        elif kind == "delete_target":
            doc = App.ActiveDocument
            if doc is not None and target is not None:
                if _BROWSER is not None:
                    _BROWSER.delete_object(doc, target)
                else:
                    import FreeCADGui as Gui

                    Gui.Selection.clearSelection()
                    Gui.Selection.addSelection(
                        doc.Name, target.Name)
                    Gui.runCommand("Std_Delete")
        elif kind == "show_all":
            doc = App.ActiveDocument
            if doc is not None and _BROWSER is not None:
                _BROWSER.show_all(doc)
        elif kind == "show_hide_target":
            if target is not None:
                _set_object_visible(
                    target, not _object_visible(target))
                if _BROWSER is not None:
                    _BROWSER.refresh(force=True)
        elif kind == "isolate_target":
            doc = App.ActiveDocument
            if doc is not None and target is not None \
                    and _BROWSER is not None:
                _BROWSER.isolate_object(doc, target)
        elif kind == "set_orbit_centre":
            _ORBIT_CENTRE = pick_point
        elif kind == "reset_orbit_centre":
            _ORBIT_CENTRE = None
        elif kind == "panel_ok":
            self._panel_button_click("ok")
        elif kind == "panel_cancel":
            self._panel_button_click("cancel")
        return True

    def _panel_button_click(self, which):
        """Click the open panel's visible OK/Cancel button --
        the same path a mouse click on it takes."""
        from PySide import QtWidgets

        mw = self.mw
        wanted = (QtWidgets.QDialogButtonBox.Ok
                  if which == "ok"
                  else QtWidgets.QDialogButtonBox.Cancel)
        for box in mw.findChildren(
                QtWidgets.QDialogButtonBox):
            button = box.button(wanted)
            if button is not None and button.isVisible() \
                    and button.isEnabled():
                button.click()
                return True
        if which == "cancel":
            try:
                import FreeCADGui as Gui

                Gui.Control.closeDialog()
                return True
            except Exception:
                return False
        return False


def marking_menu():
    """The live marking-menu wrapper, or None."""
    return _MARKING


def marking_menu_visible():
    return _MARKING is not None and _MARKING.is_visible()


def hide_marking_menu():
    if _MARKING is not None:
        _MARKING.hide()


def _open_marking_menu(view_widget, local_pos, global_pos):
    """Build the context for a canvas right-click and show
    the menu at the cursor.  Returns True when shown."""
    global _MARKING
    mw = _main_window()
    view = _active_view()
    if mw is None or view is None:
        return False
    if _MARKING is None:
        _MARKING = _MarkingMenu(mw)
    sketch = _sketch_in_edit()
    panel_open = False
    try:
        import ModernDisplayGuided as Guided

        panel_open = bool(Guided.guided_panel_open())
    except Exception:
        panel_open = False
    # The pick position is in view-widget coordinates; the
    # event target may be a child of the viewer widget.
    view_pos = local_pos
    try:
        viewer = view.getViewer()
        graphics = view.graphicsView()
    except Exception:
        viewer = None
        graphics = None
    if graphics is not None and view_widget is not graphics:
        try:
            view_pos = view_widget.mapTo(graphics, local_pos)
        except Exception:
            view_pos = local_pos
    kind, target, component, point = _marking_pick(
        view, view_pos)
    if sketch is not None:
        kind = "sketch_edit"
        target = sketch
        component = ""
    elif kind == "nothing":
        kind, target, component = \
            _marking_selection_context()
    elif not panel_open:
        # Acting on what is under the cursor: make it the
        # selection, so the tool the user picks next works
        # on it.  A guided panel keeps its own pick state,
        # and sketch edit keeps its geometry selection.
        try:
            import FreeCADGui as Gui

            doc = App.ActiveDocument
            if doc is not None and target is not None:
                Gui.Selection.clearSelection()
                if component:
                    Gui.Selection.addSelection(
                        doc.Name, target.Name, component)
                else:
                    Gui.Selection.addSelection(
                        doc.Name, target.Name)
        except Exception:
            pass
    doc = App.ActiveDocument
    undo_count = redo_count = 0
    if doc is not None:
        try:
            undo_count = int(doc.UndoCount)
            redo_count = int(doc.RedoCount)
        except Exception:
            undo_count = redo_count = 0
    isolated = bool(
        _BROWSER is not None and doc is not None
        and doc.Name in getattr(_BROWSER, "_isolated", {}))
    sketch_selection = False
    if kind == "sketch_edit":
        try:
            import FreeCADGui as Gui

            sketch_selection = bool(
                Gui.Selection.getSelectionEx())
        except Exception:
            sketch_selection = False
    panel_ok_ready = True
    if panel_open:
        # OK mirrors the panel's own OK button: greyed while
        # the panel still waits for a pick, with the reason.
        from PySide import QtWidgets

        panel_ok_ready = False
        for box in mw.findChildren(
                QtWidgets.QDialogButtonBox):
            button = box.button(
                QtWidgets.QDialogButtonBox.Ok)
            if button is not None and button.isVisible() \
                    and button.isEnabled():
                panel_ok_ready = True
                break
    context = marking_context(
        kind,
        target_label=(target.Label if target is not None
                      else ""),
        panel_open=panel_open,
        undo_count=undo_count, redo_count=redo_count,
        last=_LAST_COMMAND, isolated=isolated,
        orbit_centre_set=_ORBIT_CENTRE is not None,
        has_pick_point=point is not None,
        target_visible=(_object_visible(target)
                        if target is not None else True),
        sketch_selection=sketch_selection,
        panel_ok_ready=panel_ok_ready)
    _MARKING.show_at(global_pos, context, target, component,
                     point)
    return True


def _is_canvas_widget(widget):
    """True when ``widget`` is the 3D view or inside it --
    never the browser tree, timeline, ribbon or a dock."""
    from PySide import QtWidgets

    current = widget
    while current is not None:
        if current.metaObject().className() \
                == "Gui::View3DInventorViewer":
            return True
        current = current.parentWidget() \
            if isinstance(current, QtWidgets.QWidget) \
            else None
    return False


def _make_marking_filter():
    from PySide import QtCore

    class MarkingFilter(QtCore.QObject):
        """Application filter, installed only while the
        chrome is applied and the marking-menu switch is on.
        It claims right-clicks on the 3D view, Esc and
        click-away while the menu is open, and nothing else:
        every other event reaches its widget untouched, so
        the browser tree, timeline, S quick bar and sketch
        tools keep their own behaviour."""

        def eventFilter(self, watched, event):
            try:
                return self._filter(watched, event)
            except Exception:
                return False

        def _filter(self, watched, event):
            from PySide import QtCore, QtWidgets

            if not (chrome_is_applied()
                    and marking_menu_enabled()):
                return False
            menu = _MARKING
            menu_open = menu is not None and menu.is_visible()
            event_type = event.type()
            if event_type == QtCore.QEvent.KeyPress \
                    and menu_open \
                    and event.key() == QtCore.Qt.Key_Escape:
                menu.hide()
                return True
            if event_type not in (
                    QtCore.QEvent.MouseButtonPress,
                    QtCore.QEvent.MouseButtonRelease,
                    QtCore.QEvent.MouseMove):
                return False
            global_pos = event.globalPosition().toPoint() \
                if hasattr(event, "globalPosition") \
                else event.globalPos()
            if menu_open and menu._submenu is not None \
                    and menu._submenu.isVisible():
                # The submenu owns the mouse until it closes.
                return False
            inside_menu = menu_open and menu.widget.geometry() \
                .contains(global_pos)
            if event_type == QtCore.QEvent.MouseButtonPress:
                if menu_open and not inside_menu:
                    # Click away (either button) dismisses
                    # without running anything; the click is
                    # spent on the dismissal.
                    menu.hide()
                    if event.button() \
                            == QtCore.Qt.RightButton \
                            and _is_canvas_widget(watched):
                        # A fresh right-click elsewhere on
                        # the canvas reopens there instead.
                        return self._press(watched, event,
                                           global_pos)
                    return True
                if event.button() == QtCore.Qt.RightButton \
                        and _is_canvas_widget(watched):
                    return self._press(watched, event,
                                       global_pos)
                return False
            if event_type == QtCore.QEvent.MouseMove:
                # Swallow the flick drag so the view does not
                # pan or orbit under the menu.
                return bool(menu_open
                            and menu.press_global is not None
                            and event.buttons()
                            & QtCore.Qt.RightButton)
            # MouseButtonRelease: a flick through a slot runs
            # it; a plain click leaves the menu open.
            if menu_open and menu.press_global is not None \
                    and event.button() \
                    == QtCore.Qt.RightButton:
                dx = global_pos.x() - menu.press_global.x()
                dy = global_pos.y() - menu.press_global.y()
                menu.press_global = None
                key = marking_slot_for_direction(dx, dy)
                if key is not None:
                    item = menu.slot_item(key)
                    if item is not None and item["enabled"]:
                        menu.invoke(item)
                return True
            return False

        def _press(self, watched, event, global_pos):
            local = event.position().toPoint() \
                if hasattr(event, "position") else event.pos()
            if _open_marking_menu(watched, local, global_pos):
                return True
            return False

    return MarkingFilter()


def refresh_marking_menu():
    """Install the canvas right-click filter while the
    chrome is applied and the switch is on; remove it (and
    hide the menu) otherwise, restoring the earlier
    right-click behaviour exactly."""
    global _MARKING_FILTER
    from PySide import QtWidgets

    app = QtWidgets.QApplication.instance()
    if app is None:
        return False
    want = chrome_is_applied() and marking_menu_enabled()
    if want and _MARKING_FILTER is None:
        _MARKING_FILTER = _make_marking_filter()
        app.installEventFilter(_MARKING_FILTER)
    elif not want and _MARKING_FILTER is not None:
        app.removeEventFilter(_MARKING_FILTER)
        _MARKING_FILTER = None
        hide_marking_menu()
    return want


def marking_filter_installed():
    return _MARKING_FILTER is not None


# ---------------------------------------------------------------------------
# UI-8 dialog placement and panel chrome (switch
# ``modern_chrome_panel_placement``, default ON): guided
# panels at the right edge of the view below the ribbon,
# titled with the tool name, OK/Cancel at the bottom right,
# collapse chevron.  Measured first (fresh HOME, block
# model): panels live in the Tasks dock, which by default is
# an overlay container floating over the right side of the
# canvas (491 px wide, vertically centred, title "Tasks",
# OK/Cancel in a row at the TOP of the panel, not
# right-aligned); the sketch palette is already a proper
# right dock below the ribbon; the Form panel is a bottom
# dock the chrome guard hides within one tick; assembly
# panels share the Tasks dock with the feature panels.
# Resizing the overlay container to the canvas right edge
# sticks until the window resizes (the overlay manager then
# recomputes its earlier geometry) or the panel closes (it
# snaps back), so placement is applied by the thin panel
# base on open and re-asserted by the guard timer, and
# restoring is putting the snapshot geometry, title and
# button row back.  A Tasks dock that is not an overlay
# (overlay turned off in preferences) is docked right
# instead and restored to its snapshot area.  Presentation
# only: no panel logic changes, and OK/Cancel remain the
# panel's own buttons (the marking menu clicks them).
# There is no pin -- nothing honest to pin to yet.
# ---------------------------------------------------------------------------

PANEL_PLACEMENT_WIDTH = 340
PANEL_COLLAPSED_WIDTH = 40
PANEL_TITLE_BAR_HEIGHT = 24

_PANEL_PLACE = None   # live guided-panel placement state
_FORM_PLACE = None    # live Form-panel placement state
_PANEL_TITLE_BAR = None
_FORM_TITLE_BAR = None


def panel_placement_enabled():
    """The UI-8 D8 switch, default ON: guided panels at the
    right edge of the view in the chrome.  OFF restores the
    earlier panel placement exactly."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        return bool(group.GetBool(
            _Registry.toggle("modern_chrome_panel_placement")
            ["param"], True))
    except Exception:
        return True


def set_panel_placement_enabled(enabled):
    """Persist the placement switch and apply it now: on
    places an open panel (and an open Form panel) at the
    right edge; off returns them to their earlier placement
    while they stay open."""
    try:
        group = App.ParamGet(_Registry.PARAM_GROUP)
        group.SetBool(
            _Registry.toggle("modern_chrome_panel_placement")
            ["param"], bool(enabled))
    except Exception:
        pass
    if enabled:
        refresh_panel_placement()
    else:
        restore_panel_placement()
        restore_form_placement()


def panel_display_title(command_name):
    """The title-bar name for a guided panel: the real tool
    name in plain words ("Extrude", "Ground component"),
    without the product prefix the panel heading carries."""
    title = str(command_name or "Panel").strip()
    if title.startswith("Modern "):
        title = title[len("Modern "):].strip()
    return title or "Panel"


def _tasks_dock(mw):
    from PySide import QtWidgets

    return mw.findChild(QtWidgets.QDockWidget, "Tasks")


def _overlay_container(tasks):
    """The overlay container holding the Tasks dock, or None
    when the dock is a normal docked/floating dock."""
    widget = tasks.parentWidget() if tasks is not None else None
    while widget is not None:
        if widget.objectName() in ("OverlayRight",
                                   "OverlayLeft",
                                   "OverlayTop",
                                   "OverlayBottom"):
            return widget
        widget = widget.parentWidget()
    return None


def _panel_target_rect(mw, collapsed):
    """Right edge of the canvas, below the ribbon: the
    central view's right edge (so a visible sketch palette
    or Form dock on the right keeps its space and the panel
    sits beside it), its top and its height."""
    from PySide import QtCore

    central = mw.centralWidget()
    if central is not None and central.width() > 0:
        right = central.x() + central.width()
        top = central.y()
        height = central.height()
    else:
        right = mw.width()
        top = 0
        height = mw.height()
    width = (PANEL_COLLAPSED_WIDTH if collapsed
             else PANEL_PLACEMENT_WIDTH)
    width = min(width, max(PANEL_COLLAPSED_WIDTH, right))
    return QtCore.QRect(right - width, top, width, height)


def _make_title_bar(parent, bar_name, title_name,
                    collapse_name, on_collapse):
    """Title bar: tool name on the left, collapse chevron
    on the right.  The chevron really collapses/expands
    the panel; there is no pin (nothing to pin to yet)."""
    from PySide import QtCore, QtWidgets

    bar = QtWidgets.QWidget(parent)
    bar.setObjectName(bar_name)
    bar.setAutoFillBackground(True)
    layout = QtWidgets.QHBoxLayout(bar)
    layout.setContentsMargins(8, 2, 4, 2)
    layout.setSpacing(4)
    title = QtWidgets.QLabel("", bar)
    title.setObjectName(title_name)
    title.setMinimumWidth(0)
    font = title.font()
    font.setBold(True)
    title.setFont(font)
    layout.addWidget(title, 1)
    chevron = QtWidgets.QToolButton(bar)
    chevron.setObjectName(collapse_name)
    chevron.setText("\u203a")
    chevron.setToolTip("Collapse panel")
    chevron.setFixedSize(24, 20)
    chevron.clicked.connect(lambda _c=False: on_collapse())
    layout.addWidget(chevron)
    bar.setMinimumWidth(0)
    bar.setFixedHeight(PANEL_TITLE_BAR_HEIGHT)
    bar.hide()
    return bar


def _show_title_bar(bar, parent, title, collapsed):
    from PySide import QtWidgets

    if bar.parentWidget() is not parent:
        bar.setParent(parent)
    label = bar.findChild(QtWidgets.QLabel)
    if label is not None:
        label.setText(title)
    chevron = bar.findChild(QtWidgets.QToolButton)
    if chevron is not None:
        chevron.setText("\u2039" if collapsed else "\u203a")
        chevron.setToolTip("Expand panel" if collapsed
                           else "Collapse panel")
    bar.setGeometry(0, 0, parent.width(),
                    PANEL_TITLE_BAR_HEIGHT)
    bar.show()
    bar.raise_()


def _panel_button_box(tasks):
    """The open panel's OK/Cancel button box inside the
    Tasks dock (visible one preferred), or None."""
    from PySide import QtWidgets

    first = None
    for box in tasks.findChildren(QtWidgets.QDialogButtonBox):
        if first is None:
            first = box
        if box.isVisible():
            return box
    return first


def _place_panel_buttons(tasks, state):
    """Move the panel's own OK/Cancel row to the bottom of
    the panel, right-aligned.  The buttons themselves are
    untouched -- same widgets, same clicks."""
    from PySide import QtCore, QtWidgets

    box = _panel_button_box(tasks)
    if box is None:
        return False
    edit = box.parentWidget()
    panel_widget = edit.parentWidget() if edit else None
    layout = (panel_widget.layout()
              if panel_widget is not None else None)
    if edit is None or layout is None:
        return False
    if "button_policy" not in state:
        policy = box.sizePolicy()
        state["button_policy"] = (policy.horizontalPolicy(),
                                  policy.verticalPolicy())
    if layout.indexOf(edit) < 0:
        layout.addWidget(edit)
    edit.layout().setAlignment(box, QtCore.Qt.AlignRight)
    box.setSizePolicy(QtWidgets.QSizePolicy.Fixed,
                      QtWidgets.QSizePolicy.Fixed)
    return True


def _restore_panel_buttons(tasks, state, width=None):
    """Put the OK/Cancel row back at the top of the panel,
    full width, exactly as it was before placement."""
    from PySide import QtCore, QtWidgets

    box = _panel_button_box(tasks)
    if box is None:
        return False
    edit = box.parentWidget()
    panel_widget = edit.parentWidget() if edit else None
    layout = (panel_widget.layout()
              if panel_widget is not None else None)
    if edit is None or layout is None:
        return False
    if layout.indexOf(edit) >= 0:
        layout.removeWidget(edit)
    policy = state.get("button_policy")
    if policy is not None:
        box.setSizePolicy(policy[0], policy[1])
    else:
        box.setSizePolicy(QtWidgets.QSizePolicy.Expanding,
                          QtWidgets.QSizePolicy.Fixed)
    # No alignment: the earlier row stretches full width.
    # (AlignLeft would hold it at its placed width --
    # measured.)
    edit.layout().setAlignment(box, QtCore.Qt.Alignment())
    # The dock width lags the container resize by a layout
    # turn (measured), so restore to the snapshot width.
    edit_width = width or tasks.width()
    edit.setGeometry(0, 0, edit_width, 43)
    box.setGeometry(9, 9, max(0, edit_width - 18), 25)
    edit.layout().invalidate()
    edit.layout().activate()
    box.updateGeometry()
    return True


def apply_panel_placement(panel=None):
    """Place the open guided panel at the right edge of
    the view below the ribbon, titled with the tool name,
    OK/Cancel at the bottom right.  Called by the thin
    panel base on open/status refresh and re-asserted by
    the guard timer.  No-op unless the chrome is applied
    and the placement switch is on."""
    global _PANEL_PLACE, _PANEL_TITLE_BAR
    if not chrome_is_applied() or not panel_placement_enabled():
        return False
    mw = _main_window()
    if mw is None:
        return False
    if panel is None:
        try:
            import ModernDisplayPanelBase as _PanelBase

            panel = _PanelBase.get_active_panel()
        except Exception:
            panel = None
    if panel is None or getattr(panel, "_closed", False):
        return False
    tasks = _tasks_dock(mw)
    if tasks is None:
        return False
    from PySide import QtCore

    overlay = _overlay_container(tasks)
    if _PANEL_PLACE is None:
        # Snapshot the earlier placement once, before the
        # first move, so switch/chrome off restores it
        # exactly.  A following panel keeps this snapshot:
        # the container snaps back on close (measured), and
        # a panel-to-panel handover must not snapshot the
        # placed geometry as the "earlier" placement.
        _PANEL_PLACE = {
            "panel": panel,
            "mode": "overlay" if overlay is not None else "dock",
            "snapshot_geometry": QtCore.QRect(
                overlay.geometry() if overlay is not None
                else tasks.geometry()),
            "snapshot_area": mw.dockWidgetArea(tasks),
            "snapshot_title": tasks.windowTitle(),
            "collapsed": False,
        }
    else:
        _PANEL_PLACE["panel"] = panel
    state = _PANEL_PLACE
    title = panel_display_title(
        getattr(panel, "_command_name", "Panel"))
    state["title"] = title
    target = _panel_target_rect(mw, state["collapsed"])
    if overlay is not None:
        if overlay.geometry() != target:
            overlay.setGeometry(target)
    else:
        if mw.dockWidgetArea(tasks) != \
                QtCore.Qt.RightDockWidgetArea:
            mw.addDockWidget(
                QtCore.Qt.RightDockWidgetArea, tasks)
            tasks = _tasks_dock(mw)
            if tasks is None:
                return False
        if abs(tasks.width() - target.width()) > 2:
            mw.resizeDocks([tasks], [target.width()],
                           QtCore.Qt.Horizontal)
    tasks.setWindowTitle(title)
    if tasks.isVisible():
        _place_panel_buttons(tasks, state)
        if _PANEL_TITLE_BAR is None:
            _PANEL_TITLE_BAR = _make_title_bar(
                overlay if overlay is not None else tasks,
                "ModernChromePanelTitleBar",
                "ModernChromePanelTitle",
                "ModernChromePanelCollapse",
                toggle_panel_collapsed)
        _show_title_bar(
            _PANEL_TITLE_BAR,
            overlay if overlay is not None else tasks,
            title, state["collapsed"])
    # Status text must still wrap inside the narrower
    # panel (HX-1 fitting, through the thin base).
    try:
        import ModernDisplayPanelBase as _PanelBase

        _PanelBase.fit_panel_form(getattr(panel, "form", None))
    except Exception:
        pass
    return True


def restore_panel_placement():
    """Return the guided panel to its earlier placement,
    title and button position (switch or chrome off, panel
    stays open).  Returns True when a placement was live."""
    global _PANEL_PLACE
    if _PANEL_PLACE is None:
        if _PANEL_TITLE_BAR is not None:
            _PANEL_TITLE_BAR.hide()
        return False
    state = _PANEL_PLACE
    _PANEL_PLACE = None
    if _PANEL_TITLE_BAR is not None:
        _PANEL_TITLE_BAR.hide()
    mw = _main_window()
    if mw is None:
        return True
    tasks = _tasks_dock(mw)
    if tasks is None:
        return True
    from PySide import QtCore

    tasks.setWindowTitle(state.get("snapshot_title") or "Tasks")
    overlay = _overlay_container(tasks)
    if state.get("mode") == "overlay" and overlay is not None:
        # Geometry first: the button row restores to the
        # earlier panel width, not the placed width.
        overlay.setGeometry(state["snapshot_geometry"])
    elif state.get("mode") == "dock":
        area = state.get("snapshot_area")
        if area and area != QtCore.Qt.NoDockWidgetArea \
                and mw.dockWidgetArea(tasks) != area:
            mw.addDockWidget(area, tasks)
            tasks = _tasks_dock(mw)
        if tasks is not None:
            width = state["snapshot_geometry"].width()
            if width > 0 and abs(tasks.width() - width) > 2:
                mw.resizeDocks([tasks], [width],
                               QtCore.Qt.Horizontal)
    if tasks is not None:
        _restore_panel_buttons(
            tasks, state,
            width=state["snapshot_geometry"].width())
    return True


def panel_placement_closed(panel):
    """The placed panel closed: drop the title bar and the
    placement state and give the dock its earlier title
    back.  The overlay container snaps back on its own on
    close (measured), so its geometry is left alone."""
    global _PANEL_PLACE
    if _PANEL_PLACE is None \
            or _PANEL_PLACE.get("panel") is not panel:
        return False
    state = _PANEL_PLACE
    _PANEL_PLACE = None
    if _PANEL_TITLE_BAR is not None:
        _PANEL_TITLE_BAR.hide()
    mw = _main_window()
    tasks = _tasks_dock(mw) if mw is not None else None
    if tasks is not None:
        tasks.setWindowTitle(
            state.get("snapshot_title") or "Tasks")
    return True


def toggle_panel_collapsed():
    """Collapse the placed panel to a narrow strip at the
    right edge, or expand it back.  Real collapse: the
    panel content and its OK/Cancel are out of view until
    expanded (the marking menu can still confirm/cancel)."""
    if _PANEL_PLACE is None:
        return False
    _PANEL_PLACE["collapsed"] = not _PANEL_PLACE["collapsed"]
    return apply_panel_placement(_PANEL_PLACE.get("panel"))


def panel_placement_state():
    """Gate-readable placement facts, or None when no
    guided panel is placed."""
    if _PANEL_PLACE is None:
        return None
    return {"mode": _PANEL_PLACE.get("mode"),
            "collapsed": bool(_PANEL_PLACE.get("collapsed")),
            "title": _PANEL_PLACE.get("title")}


def panel_title_bar():
    return _PANEL_TITLE_BAR


def apply_form_placement():
    """Dock the open Form panel at the right edge like the
    guided panels, titled "Form", with the same collapse
    chevron.  No-op unless the chrome is applied, the
    placement switch is on and the Form panel is open."""
    global _FORM_PLACE, _FORM_TITLE_BAR
    if not chrome_is_applied() or not panel_placement_enabled():
        return False
    mw = _main_window()
    if mw is None:
        return False
    from PySide import QtCore, QtWidgets

    dock = mw.findChild(QtWidgets.QDockWidget, "ModernFormDock")
    if dock is None or not dock.isVisible():
        return False
    if _FORM_PLACE is None:
        _FORM_PLACE = {
            "snapshot_geometry": QtCore.QRect(dock.geometry()),
            "snapshot_area": mw.dockWidgetArea(dock),
            "snapshot_title": dock.windowTitle(),
            "snapshot_allowed": dock.allowedAreas(),
            "collapsed": False,
        }
    state = _FORM_PLACE
    dock.setAllowedAreas(QtCore.Qt.RightDockWidgetArea
                         | QtCore.Qt.BottomDockWidgetArea)
    if mw.dockWidgetArea(dock) != QtCore.Qt.RightDockWidgetArea:
        mw.addDockWidget(QtCore.Qt.RightDockWidgetArea, dock)
        dock = mw.findChild(QtWidgets.QDockWidget,
                            "ModernFormDock")
        if dock is None:
            return False
        dock.show()
    width = (PANEL_COLLAPSED_WIDTH if state["collapsed"]
             else PANEL_PLACEMENT_WIDTH)
    # The Form content's minimum width otherwise holds the
    # dock wider than the panel width (measured 444 px):
    # fit it like a guided panel form (HX-1) so the right
    # edge width and the collapse are both reachable.
    try:
        import ModernDisplayPanelBase as _PanelBase

        dock.setMinimumWidth(0)
        if dock.widget() is not None:
            _PanelBase.fit_panel_form(dock.widget())
            for spin in dock.widget().findChildren(
                    QtWidgets.QAbstractSpinBox):
                spin.setMinimumWidth(0)
    except Exception:
        pass
    if abs(dock.width() - width) > 2:
        mw.resizeDocks([dock], [width], QtCore.Qt.Horizontal)
    dock.setWindowTitle("Form")
    if _FORM_TITLE_BAR is None:
        _FORM_TITLE_BAR = _make_title_bar(
            dock, "ModernChromeFormTitleBar",
            "ModernChromeFormTitle",
            "ModernChromeFormCollapse",
            toggle_form_collapsed)
    _show_title_bar(_FORM_TITLE_BAR, dock, "Form",
                    state["collapsed"])
    return True


def restore_form_placement():
    """Return the Form panel to its earlier dock (bottom,
    tabbed with the timeline) and title."""
    global _FORM_PLACE
    if _FORM_PLACE is None:
        if _FORM_TITLE_BAR is not None:
            _FORM_TITLE_BAR.hide()
        return False
    state = _FORM_PLACE
    _FORM_PLACE = None
    if _FORM_TITLE_BAR is not None:
        _FORM_TITLE_BAR.hide()
    mw = _main_window()
    if mw is None:
        return True
    from PySide import QtCore, QtWidgets

    dock = mw.findChild(QtWidgets.QDockWidget, "ModernFormDock")
    if dock is None:
        return True
    dock.setWindowTitle(state.get("snapshot_title")
                        or "Modern Form")
    dock.setAllowedAreas(state.get("snapshot_allowed")
                         or QtCore.Qt.BottomDockWidgetArea)
    area = state.get("snapshot_area")
    if not area or area == QtCore.Qt.NoDockWidgetArea:
        area = QtCore.Qt.BottomDockWidgetArea
    if mw.dockWidgetArea(dock) != area:
        was_visible = dock.isVisible()
        mw.addDockWidget(area, dock)
        dock = mw.findChild(QtWidgets.QDockWidget,
                            "ModernFormDock")
        if dock is None:
            return True
        if area == QtCore.Qt.BottomDockWidgetArea:
            timeline = mw.findChild(QtWidgets.QDockWidget,
                                    "ModernTimeline")
            if timeline is not None:
                mw.tabifyDockWidget(timeline, dock)
        dock.setVisible(was_visible)
    return True


def toggle_form_collapsed():
    if _FORM_PLACE is None:
        return False
    _FORM_PLACE["collapsed"] = not _FORM_PLACE["collapsed"]
    return apply_form_placement()


def form_placement_state():
    if _FORM_PLACE is None:
        return None
    return {"collapsed": bool(_FORM_PLACE.get("collapsed")),
            "title": "Form"}


def form_title_bar():
    return _FORM_TITLE_BAR


def refresh_panel_placement():
    """Guard-timer / takeover backstop: re-assert the
    right-edge placement for an open guided panel and an
    open Form panel while the chrome and the placement
    switch are on; clean up after a panel that closed
    without the base hook running."""
    if not chrome_is_applied() or not panel_placement_enabled():
        return False
    placed = False
    try:
        import ModernDisplayPanelBase as _PanelBase

        panel = _PanelBase.get_active_panel()
        if panel is not None \
                and _PanelBase.guided_task_panel_open():
            placed = apply_panel_placement(panel)
        elif _PANEL_PLACE is not None:
            placed_panel = _PANEL_PLACE.get("panel")
            if placed_panel is None or getattr(
                    placed_panel, "_closed", False) \
                    or getattr(placed_panel, "_torn_down",
                               False):
                panel_placement_closed(placed_panel)
    except Exception:
        pass
    if apply_form_placement():
        placed = True
    return placed
