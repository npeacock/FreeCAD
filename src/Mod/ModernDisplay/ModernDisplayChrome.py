# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modern chrome layout (UI-1/UI-2): toggleable full-chrome shell.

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
that pretend to work.  Icon artwork is the existing Modern
Display icon set for now; lookalike icons are a later piece.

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
# takeover but may still appear when a sketch enters edit (the
# contextual sketch tab is a later piece).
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
_MODIFY_PANEL = ("Modify", (
    ("Press Pull", None, _NOT_YET),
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

# Sketch is a contextual tab in the reference layout: it
# replaces the ribbon while a sketch is in edit.  UI-1 keeps
# the sketch palette for that (later piece); the tab data is
# recorded here so the plan and the gate share one list.
SKETCH_TAB_PANELS = (
    ("Create", (
        "Line", "Rectangle", "Circle", "Arc", "Polygon",
        "Ellipse", "Slot", "Spline", "Conic Curve", "Point",
        "Text", "Mirror", "Circular Pattern",
        "Rectangular Pattern", "Project / Include",
    )),
    ("Modify", (
        "Fillet", "Trim", "Extend", "Break", "Sketch Scale",
        "Offset", "Move/Copy",
    )),
    ("Constraints", (
        "Coincident", "Collinear", "Concentric", "Midpoint",
        "Fix/UnFix", "Parallel", "Perpendicular",
        "Horizontal/Vertical", "Tangent", "Equal",
        "Symmetry", "Curvature",
    )),
    ("Configure", ("Configure",)),
    ("Inspect", ("Measure", "Sketch Dimension")),
    ("Insert", ("Insert DXF", "Insert SVG", "Insert Image")),
    ("Select", ("Selection Filters", "Selection Sets")),
    ("Finish Sketch", ("Finish Sketch",)),
)


def ribbon_tab_names():
    return tuple(name for name, _panels in RIBBON_TABS)


def ribbon_panels(tab_name):
    for name, panels in RIBBON_TABS:
        if name == tab_name:
            return panels
    return ()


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


# ---------------------------------------------------------------------------
# Takeover / restore
# ---------------------------------------------------------------------------

_SNAPSHOT = None   # visibility snapshot while chrome is on
_RIBBON = None     # live ribbon widget wrapper
_BROWSER = None    # live browser widget wrapper
_GUARD_TIMER = None

# Docks the guard never hides: ours, plus the sketch palette
# (it appears when a sketch enters edit; the contextual
# sketch tab replaces it in a later piece).
_GUARD_KEEP_DOCKS = _KEEP_VISIBLE_DOCKS + (
    "ModernSketchPaletteDock",
)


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
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        name = dock.objectName()
        if name in _GUARD_KEEP_DOCKS:
            continue
        if name == "Tasks" and panel_open:
            continue
        if dock.isVisible():
            dock.hide()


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
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if dock.objectName() in _KEEP_VISIBLE_DOCKS:
            dock.show()
    for dock in mw.findChildren(QtWidgets.QDockWidget):
        if dock.objectName() not in _KEEP_VISIBLE_DOCKS:
            dock.hide()
    if ribbon_dock is not None:
        ribbon_dock.raise_()
    if browser_dock is not None:
        browser_dock.raise_()
    _start_guard(mw)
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
    for name in (RIBBON_DOCK_OBJECT_NAME,
                 BROWSER_DOCK_OBJECT_NAME):
        dock = mw.findChild(QtWidgets.QDockWidget, name)
        if dock is not None:
            dock.hide()
    snap = _SNAPSHOT
    _SNAPSHOT = None
    if snap is None:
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

def _run_ribbon_command(command):
    import FreeCADGui as Gui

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
        cube.setEnabled(False)
        cube.setToolTip(
            "The view cube and navigation bar are not "
            "available yet. Orbit and zoom work as before.")
        self._cube_button = cube
        settings = QtWidgets.QPushButton("Settings", self.widget)
        settings.setObjectName("ModernChromeSettings")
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
        self.visible_compact = None
        self.panels_collapsed = False
        self._built_key = None
        self._building = False
        self._install_resize_watcher()
        self.show_tab("Solid")
        self.refresh_appbar()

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

        button(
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
        button(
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
        self._appbar_timer = QtCore.QTimer(self.widget)
        self._appbar_timer.setInterval(500)
        self._appbar_timer.timeout.connect(
            self._refresh_appbar_state)
        self._appbar_timer.start()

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
            self._cube_button.show()
            self._settings_button.show()
            self._appbar_on = on
            self.widget.updateGeometry()
        self._refresh_appbar_state()

    def _run_stock(self, command):
        import FreeCADGui as Gui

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

    def _rebuild_doc_tabs(self, signature):
        from PySide import QtWidgets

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
        finally:
            self._building = False

    def _tool_action(self, menu, panel_name, label, command,
                     reason):
        import ModernDisplayCmd

        action = menu.addAction(label)
        action.setObjectName(
            "ModernChromeDropdownTool_%s_%s"
            % (panel_name, label))
        if command is None:
            action.setEnabled(False)
            action.setToolTip(
                "%s. %s" % (label, reason or _NOT_YET))
        else:
            icon = ModernDisplayCmd.modern_command_icon(command)
            if icon is not None:
                action.setIcon(icon)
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

        import ModernDisplayCmd

        panel = QtWidgets.QWidget(self._panel_host)
        panel.setObjectName("ModernChromePanel_" + panel_name)
        panel.setSizePolicy(QtWidgets.QSizePolicy.Fixed,
                            QtWidgets.QSizePolicy.Preferred)
        layout = QtWidgets.QVBoxLayout(panel)
        layout.setContentsMargins(2, 0, 2, 0)
        layout.setSpacing(1)
        tools_row = QtWidgets.QHBoxLayout()
        tools_row.setSpacing(self.TOOL_SPACING)
        visible_tools = (tools[:1 + compact]
                         if compact >= 0 else ())
        buttons = []
        for position, (label, command, reason) in enumerate(
                visible_tools):
            large = position == 0
            button = QtWidgets.QToolButton(panel)
            button.setObjectName("ModernChromeTool_" + label)
            button.setAccessibleName(label)
            icon = None
            if command is not None:
                icon = ModernDisplayCmd.modern_command_icon(
                    command)
            if large:
                button.setFixedSize(self.LARGE_WIDTH,
                                    self.LARGE_HEIGHT)
                button.setIconSize(QtCore.QSize(
                    self.LARGE_ICON, self.LARGE_ICON))
                button.setToolButtonStyle(
                    QtCore.Qt.ToolButtonTextUnderIcon)
                button.setText(self._wrap_label(label, 12))
                font = button.font()
                font.setPointSize(9)
                button.setFont(font)
            else:
                button.setFixedSize(self.COMPACT_WIDTH,
                                    self.COMPACT_HEIGHT)
                button.setIconSize(QtCore.QSize(
                    self.COMPACT_ICON, self.COMPACT_ICON))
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
            panel_name + " ▾", panel)
        caption.setObjectName(
            "ModernChromePanelLabel_" + panel_name)
        caption.setToolTip("All %s tools" % panel_name)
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
        }

    def _build_ui1_panel(self, panel_name, tools):
        """UI-1 panel, unchanged: first four text buttons, a
        chevron button for the remainder, plain caption."""
        from PySide import QtCore, QtWidgets

        import ModernDisplayCmd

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
            if command is None:
                button.setEnabled(False)
                button.setToolTip(
                    "%s. %s" % (label, reason or _NOT_YET))
            else:
                icon = ModernDisplayCmd.modern_command_icon(
                    command)
                if icon is not None:
                    button.setIcon(icon)
                button.setToolTip(label)
                button.clicked.connect(
                    lambda _checked=False, cmd=command:
                        _run_ribbon_command(cmd))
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
                if command is None:
                    action.setEnabled(False)
                    action.setToolTip(
                        "%s. %s" % (label, reason or _NOT_YET))
                else:
                    icon = ModernDisplayCmd \
                        .modern_command_icon(command)
                    if icon is not None:
                        action.setIcon(icon)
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
# Browser widget: document tree on the left.  Read-only in
# UI-1 apart from click-to-select; eye toggles, context menus
# and drag are later pieces.
# ---------------------------------------------------------------------------

class _Browser(object):
    def __init__(self, parent):
        from PySide import QtCore, QtWidgets

        self.widget = QtWidgets.QWidget(parent)
        self.widget.setObjectName("ModernChromeBrowser")
        layout = QtWidgets.QVBoxLayout(self.widget)
        layout.setContentsMargins(2, 2, 2, 2)
        self.tree = QtWidgets.QTreeWidget(self.widget)
        self.tree.setObjectName("ModernChromeBrowserTree")
        self.tree.setHeaderHidden(True)
        self.tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self.tree)
        self._signature = None
        self.refresh()
        self._timer = QtCore.QTimer(self.widget)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self.refresh)
        self._timer.start()

    def _document_signature(self):
        parts = []
        for name in sorted(App.listDocuments()):
            doc = App.getDocument(name)
            parts.append(name)
            for obj in doc.Objects:
                parts.append(obj.Name + ":" + obj.Label)
        return tuple(parts)

    def refresh(self):
        try:
            signature = self._document_signature()
        except Exception:
            return
        if signature == self._signature:
            return
        self._signature = signature
        from PySide import QtWidgets

        self.tree.clear()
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

    def _on_item_clicked(self, item, _column):
        data = item.data(0, 0x0100)
        if not data or not data[1]:
            return
        try:
            import FreeCADGui as Gui

            Gui.Selection.clearSelection()
            Gui.Selection.addSelection(data[0], data[1])
        except Exception:
            pass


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
