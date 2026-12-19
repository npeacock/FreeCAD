# verify_ui1_gui.py -- UI-1 modern chrome shell.
# D8 switch default OFF (activation changes nothing, no chrome
# docks), ON takes over the main window (ribbon tabs/panels in
# reference order, browser tree left, timeline bottom, stock
# menus/toolbars/docks hidden, task strip replaced), disabled
# tools carry plain-words reasons, ribbon buttons run the same
# registered commands, OFF restores the exact visibility
# snapshot, re-ON works.
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtWidgets
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "ui1_gui", "VERIFY_UI1_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui1_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


poll = _harness.poll


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


QtCore = None
try:
    from PySide import QtCore as _QtCore
    QtCore = _QtCore
    QtCore.QTimer.singleShot(300000, _rec.finish)
except Exception:
    pass

Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_ui1")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayRegistry as R

    mw = Gui.getMainWindow()

    def dock(name):
        return mw.findChild(QtWidgets.QDockWidget, name)

    def visibility():
        snap = {"menubar": mw.menuBar().isVisible()
                if mw.menuBar() is not None else None}
        for bar in mw.findChildren(QtWidgets.QToolBar):
            snap["tb:" + bar.objectName()] = bar.isVisible()
        for d in mw.findChildren(QtWidgets.QDockWidget):
            snap["dock:" + d.objectName()] = d.isVisible()
        return snap

    # -- default OFF -------------------------------------------------
    check("ui1_default_off", Chrome.chrome_enabled() is False)
    check("ui1_toggle_registered",
          R.toggle("modern_chrome") is not None
          and R.toggle("modern_chrome")["default"] is False)
    check("ui1_no_ribbon_dock_off",
          dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None)
    check("ui1_no_browser_dock_off",
          dock(Chrome.BROWSER_DOCK_OBJECT_NAME) is None)
    check("ui1_not_applied_off",
          Chrome.chrome_is_applied() is False)
    check("ui1_ensure_noop_off", Chrome.ensure_chrome() is False
          and dock(Chrome.RIBBON_DOCK_OBJECT_NAME) is None)

    # document for browser + ribbon command checks
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI1Doc")
    Gui.setActiveDocument(doc.Name)
    body = doc.addObject("PartDesign::Body", "Body")
    box = doc.addObject("PartDesign::AdditiveBox", "Box")
    body.addObject(box)
    box.Length = 20
    box.Width = 20
    box.Height = 20
    body.Tip = box
    doc.recompute()
    wait(0.5)

    before = visibility()

    # -- ON ----------------------------------------------------------
    # UI-5 replaced the placeholder with the real cube;
    # this gate pins the earlier window, so cube off.
    Chrome.set_viewcube_enabled(False)
    Chrome.set_chrome_enabled(True)
    wait(0.8)
    check("ui1_param_on", Chrome.chrome_enabled() is True)
    check("ui1_applied", Chrome.chrome_is_applied() is True)
    ribbon_dock = dock(Chrome.RIBBON_DOCK_OBJECT_NAME)
    browser_dock = dock(Chrome.BROWSER_DOCK_OBJECT_NAME)
    check("ui1_ribbon_visible",
          ribbon_dock is not None and ribbon_dock.isVisible())
    check("ui1_browser_visible",
          browser_dock is not None and browser_dock.isVisible())
    check("ui1_browser_left",
          mw.dockWidgetArea(browser_dock)
          == QtCore.Qt.LeftDockWidgetArea)
    check("ui1_ribbon_top",
          mw.dockWidgetArea(ribbon_dock)
          == QtCore.Qt.TopDockWidgetArea)
    timeline_dock = dock("ModernTimeline")
    check("ui1_timeline_visible_bottom",
          timeline_dock is not None
          and timeline_dock.isVisible()
          and mw.dockWidgetArea(timeline_dock)
          == QtCore.Qt.BottomDockWidgetArea)
    check("ui1_menubar_hidden",
          mw.menuBar() is None or not mw.menuBar().isVisible())
    check("ui1_toolbars_hidden",
          all(not b.isVisible()
              for b in mw.findChildren(QtWidgets.QToolBar)))
    strip_dock = dock("ModernTaskStripDock")
    check("ui1_strip_replaced",
          strip_dock is None or not strip_dock.isVisible())
    others = [d for d in mw.findChildren(QtWidgets.QDockWidget)
              if d.objectName() not in (
                  Chrome.RIBBON_DOCK_OBJECT_NAME,
                  Chrome.BROWSER_DOCK_OBJECT_NAME,
                  "ModernTimeline")]
    check("ui1_stock_docks_hidden",
          all(not d.isVisible() for d in others),
          ",".join(d.objectName() for d in others
                   if d.isVisible()))

    ribbon = Chrome.ribbon_widget()
    check("ui1_tabs_present",
          ribbon is not None
          and set(ribbon._tab_buttons) == set(
              Chrome.ribbon_tab_names())
          and "Solid" in ribbon._tab_buttons)
    check("ui1_solid_current", ribbon.current_tab == "Solid")
    solid_panels = [name for name, _t in
                    Chrome.ribbon_panels("Solid")]
    check("ui1_solid_panels_order",
          solid_panels == ["Create", "Modify", "Assemble",
                           "Configure", "Construct",
                           "Inspect", "Insert", "Select"],
          ",".join(solid_panels))
    create_tools = [label for label, _c, _r in
                    dict(Chrome.ribbon_panels("Solid"))["Create"]]
    check("ui1_create_tools_order",
          create_tools[:6] == ["New Component",
                               "Create Sketch", "Create Form",
                               "Derive", "Extrude", "Revolve"],
          ",".join(create_tools[:6]))
    extrude_btn = ribbon._tool_buttons.get("Extrude")
    check("ui1_extrude_enabled",
          extrude_btn is not None and extrude_btn.isEnabled())
    rib_btn = ribbon._tool_buttons.get("Rib")
    check("ui1_unbuilt_disabled_reason",
          rib_btn is not None and not rib_btn.isEnabled()
          and "Not available yet" in rib_btn.toolTip())
    cube = mw.findChild(QtWidgets.QPushButton,
                        "ModernChromeViewCube")
    check("ui1_view_cube_honest",
          cube is not None and not cube.isEnabled()
          and "not available yet" in cube.text())
    settings_btn = mw.findChild(QtWidgets.QPushButton,
                                "ModernChromeSettings")
    check("ui1_settings_reachable",
          settings_btn is not None and settings_btn.isEnabled())

    # browser tree lists document/body/feature; click selects
    browser = Chrome.browser_widget()
    browser.refresh()
    labels = []

    def collect(item):
        labels.append(item.text(0))
        for i in range(item.childCount()):
            collect(item.child(i))

    for i in range(browser.tree.topLevelItemCount()):
        collect(browser.tree.topLevelItem(i))
    check("ui1_browser_lists_body",
          "Body" in labels and "Box" in labels,
          ",".join(labels))

    # ribbon button runs the registered command: Fillet panel
    fillet_btn = ribbon._tool_buttons.get("Fillet")
    check("ui1_fillet_button", fillet_btn is not None)
    if fillet_btn is not None:
        fillet_btn.click()
        wait(1.0)
    check("ui1_ribbon_runs_command",
          bool(Gui.Control.activeDialog()))
    if bool(Gui.Control.activeDialog()):
        Gui.Control.closeDialog()
        wait(0.5)

    # other tab present and switchable
    ribbon.show_tab("Manage")
    wait(0.3)
    check("ui1_manage_tab",
          ribbon.current_tab == "Manage"
          and "Versions" in ribbon._tool_buttons)
    ribbon.show_tab("Solid")
    wait(0.3)

    # -- OFF restores exactly ---------------------------------------
    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui1_param_off", Chrome.chrome_enabled() is False)
    check("ui1_not_applied_after_off",
          Chrome.chrome_is_applied() is False)
    check("ui1_ribbon_hidden_off",
          not dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible())
    check("ui1_browser_hidden_off",
          not dock(Chrome.BROWSER_DOCK_OBJECT_NAME).isVisible())
    after = visibility()
    restored = all(after.get(k) == v for k, v in before.items())
    check("ui1_restore_exact", restored,
          ";".join("%s %s->%s" % (k, v, after.get(k))
                   for k, v in before.items()
                   if after.get(k) != v))

    # -- re-ON / re-OFF ----------------------------------------------
    Chrome.set_chrome_enabled(True)
    wait(0.5)
    check("ui1_reon",
          dock(Chrome.RIBBON_DOCK_OBJECT_NAME).isVisible()
          and not mw.menuBar().isVisible())
    Chrome.set_chrome_enabled(False)
    wait(0.5)
    after2 = visibility()
    check("ui1_restore_exact_again",
          all(after2.get(k) == v for k, v in before.items()))
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui1", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui1")
_rec.finish()
