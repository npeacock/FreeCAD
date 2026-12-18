# SPDX-License-Identifier: LGPL-2.1-or-later
"""Modern chrome layout (UI-1): toggleable full-chrome shell.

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
    ribbon_dock = _ensure_ribbon_dock(mw)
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
    """Tab row + per-tab panel row.  Panels are labelled
    groups of tool buttons, reference order; the first tool
    of a panel is large, the rest compact (exact sizing is a
    later polish piece)."""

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
        # Honest placeholder: the view cube / navigation bar
        # is a later piece; say so, disabled, in plain words.
        cube = QtWidgets.QPushButton(
            "View cube — not available yet", self.widget)
        cube.setObjectName("ModernChromeViewCube")
        cube.setEnabled(False)
        cube.setToolTip(
            "The view cube and navigation bar are not "
            "available yet. Orbit and zoom work as before.")
        tab_row.addWidget(cube)
        settings = QtWidgets.QPushButton("Settings", self.widget)
        settings.setObjectName("ModernChromeSettings")
        settings.setToolTip(
            "Modern Display settings, including the switch "
            "that turns this layout off.")
        settings.clicked.connect(self._open_settings)
        tab_row.addWidget(settings)
        outer.addLayout(tab_row)

        # The full panel row is wider than a laptop window;
        # the reference layout collapses panels to dropdowns
        # (later piece).  UI-1 scrolls the row horizontally
        # instead of forcing the window wide.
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
        self._panel_widgets = []
        self._tool_buttons = {}
        self.current_tab = None
        self.show_tab("Solid")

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

    def show_tab(self, tab_name):
        from PySide import QtCore, QtWidgets

        import ModernDisplayCmd

        for name, button in self._tab_buttons.items():
            button.setChecked(name == tab_name)
        for widget in self._panel_widgets:
            self._panel_row.removeWidget(widget)
            widget.setParent(None)
            widget.deleteLater()
        self._panel_widgets = []
        self._tool_buttons = {}
        for panel_name, tools in ribbon_panels(tab_name):
            panel = QtWidgets.QWidget(self._panel_host)
            panel.setObjectName(
                "ModernChromePanel_" + panel_name)
            layout = QtWidgets.QVBoxLayout(panel)
            layout.setContentsMargins(2, 0, 2, 0)
            layout.setSpacing(1)
            tools_row = QtWidgets.QHBoxLayout()
            tools_row.setSpacing(1)
            # Reference panels collapse: a few tools show, the
            # rest live behind the panel dropdown.  UI-1 shows
            # the first four and puts the remainder in a menu
            # (disabled tools stay disabled with their reason).
            shown_tools = tools[:4]
            overflow_tools = tools[4:]
            for label, command, reason in shown_tools:
                button = QtWidgets.QPushButton(label, panel)
                button.setObjectName(
                    "ModernChromeTool_" + label)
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
                self._tool_buttons[label] = button
            if overflow_tools:
                more = QtWidgets.QPushButton("▾", panel)
                more.setObjectName(
                    "ModernChromePanelMore_" + panel_name)
                more.setToolTip(
                    "More %s tools" % panel_name)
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
                    self._tool_buttons[label] = action
                more.setMenu(menu)
                tools_row.addWidget(more)
            layout.addLayout(tools_row)
            caption = QtWidgets.QLabel(panel_name, panel)
            caption.setAlignment(QtCore.Qt.AlignCenter)
            caption.setObjectName(
                "ModernChromePanelLabel_" + panel_name)
            layout.addWidget(caption)
            self._panel_row.addWidget(panel)
            self._panel_widgets.append(panel)
        self._panel_row.addStretch(1)
        self.current_tab = tab_name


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
