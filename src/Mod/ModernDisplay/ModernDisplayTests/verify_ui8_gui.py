# verify_ui8_gui.py -- UI-8 dialog placement and panel chrome.
# Panel-placement switch default ON (chrome switch still
# default OFF); chrome off and switch off keep the earlier
# panel placement, title and OK/Cancel position exactly.
# Chrome on: guided panels sit at the right edge of the view
# below the ribbon, titled with the tool name, OK/Cancel at
# the bottom right (the panel's own buttons -- the marking
# menu still clicks them), a chevron that really collapses
# and expands the panel, the Form panel at the same right
# edge, and the sketch palette coexisting on the right.
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_rec = _harness.GateRecorder(
    "ui8_gui", "VERIFY_UI8_GUI_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_ui8_gui.%d.results" % _os.getpid()))


def check(name, cond, extra=""):
    return _rec.check(name, cond, extra)


def wait(seconds=0.8):
    end = time.time() + seconds
    while time.time() < end:
        Gui.updateGui()
        QTest.qWait(50)


try:
    QtCore.QTimer.singleShot(300000, _rec.finish)
except Exception:
    pass

Gui.activateWorkbench("ModernDisplayWorkbench")
wait(1.2)
_harness.freeze_layout()
_rec.begin_gate("gate_ui8")

try:
    import ModernDisplayChrome as Chrome
    import ModernDisplayGuided as Guided
    import ModernDisplayPanelBase as PanelBase
    import ModernDisplayRegistry as R
    import ModernDisplaySketch as Sketch

    mw = Gui.getMainWindow()
    mw.resize(1920, 1080)
    wait(0.5)

    def tasks():
        return mw.findChild(QtWidgets.QDockWidget, "Tasks")

    def overlay():
        return mw.findChild(QtWidgets.QWidget, "OverlayRight")

    def form_dock():
        return mw.findChild(QtWidgets.QDockWidget,
                            "ModernFormDock")

    def palette_dock():
        return mw.findChild(QtWidgets.QDockWidget,
                            "ModernSketchPaletteDock")

    def button_box():
        box = None
        for cand in mw.findChildren(
                QtWidgets.QDialogButtonBox):
            if cand.isVisible():
                return cand
            box = cand
        return box

    def ok_cancel():
        box = button_box()
        if box is None:
            return None, None
        return (box.button(QtWidgets.QDialogButtonBox.Ok),
                box.button(QtWidgets.QDialogButtonBox.Cancel))

    def global_rect(widget):
        top_left = widget.mapToGlobal(QtCore.QPoint(0, 0))
        return QtCore.QRect(top_left, widget.size())

    def placed(title):
        """Panel at the canvas right edge below the ribbon,
        titled, OK/Cancel bottom-right and visible."""
        ov = overlay()
        central = mw.centralWidget()
        bar = Chrome.panel_title_bar()
        ok, cancel = ok_cancel()
        if ov is None or central is None or bar is None \
                or ok is None or cancel is None:
            return False
        label = bar.findChild(QtWidgets.QLabel)
        ov_rect = global_rect(ov)
        central_rect = global_rect(central)
        cancel_rect = global_rect(cancel)
        ok_rect = global_rect(ok)
        return (
            Guided.guided_panel_open()
            and ov.width() == Chrome.PANEL_PLACEMENT_WIDTH
            and abs(ov_rect.right() - central_rect.right()) <= 2
            and abs(ov_rect.top() - central_rect.top()) <= 2
            and abs(ov.height() - central.height()) <= 2
            and tasks().windowTitle() == title
            and bar.isVisible()
            and label is not None and label.text() == title
            and ok.isVisible() and cancel.isVisible()
            and ok_rect.right() < cancel_rect.left()
            and abs(cancel_rect.right() - ov_rect.right()) <= 16
            and abs(cancel_rect.bottom() - ov_rect.bottom()) <= 16)

    def earlier_placement(snapshot):
        """UI-7 placement exactly: snapshot overlay geometry,
        Tasks title, no title bar, OK/Cancel row at the top
        spanning the panel width."""
        ov = overlay()
        box = button_box()
        bar = Chrome.panel_title_bar()
        if ov is None or box is None:
            return False
        edit = box.parentWidget()
        return (
            ov.geometry() == snapshot
            and tasks().windowTitle() == "Tasks"
            and (bar is None or not bar.isVisible())
            and edit.geometry().y() == 0
            and box.geometry().y() <= 12
            and box.width() >= tasks().width() - 24)

    def gl_widget():
        cands = [w for w in mw.findChildren(QtWidgets.QWidget)
                 if w.metaObject().className()
                 == "Gui::View3DInventorViewer"]
        return cands[0] if cands else None

    def right_click(fx=0.5, fy=0.5):
        gl = gl_widget()
        pos = QtCore.QPoint(int(gl.width() * fx),
                            int(gl.height() * fy))
        QTest.mouseClick(gl, QtCore.Qt.RightButton,
                         QtCore.Qt.NoModifier, pos)
        wait(0.7)

    # -- defaults: placement ON, chrome OFF ----------------------
    check("ui8_placement_default_on",
          Chrome.panel_placement_enabled() is True)
    toggle = R.toggle("modern_chrome_panel_placement")
    check("ui8_toggle_registered",
          toggle is not None and toggle["default"] is True
          and toggle["label"] == "Panel placement"
          and toggle["object_name"]
          == "ModernStrip_PanelPlacement"
          and toggle["strip_setting"] is True)
    check("ui8_chrome_default_off",
          Chrome.chrome_enabled() is False
          and R.toggle("modern_chrome")["default"] is False)
    check("ui8_no_placement_chrome_off",
          Chrome.panel_placement_state() is None
          and Chrome.form_placement_state() is None)
    check("ui8_title_plain_names",
          Chrome.panel_display_title("Modern Extrude")
          == "Extrude"
          and Chrome.panel_display_title("Ground component")
          == "Ground component"
          and Chrome.panel_display_title("Modern Joint")
          == "Joint")

    # -- document: a block ---------------------------------------
    for doc_name in list(App.listDocuments()):
        App.closeDocument(doc_name)
    doc = App.newDocument("UI8Doc")
    Gui.setActiveDocument(doc.Name)
    body = doc.addObject("PartDesign::Body", "Body")
    import Part

    sk = doc.addObject("Sketcher::SketchObject", "Sketch")
    body.addObject(sk)
    for a, b in (((-20, -15), (20, -15)),
                 ((20, -15), (20, 15)),
                 ((20, 15), (-20, 15)),
                 ((-20, 15), (-20, -15))):
        sk.addGeometry(Part.LineSegment(
            App.Vector(a[0], a[1], 0),
            App.Vector(b[0], b[1], 0)), False)
    pad = doc.addObject("PartDesign::Pad", "Pad")
    body.addObject(pad)
    pad.Profile = sk
    pad.Length = 10.0
    body.Tip = pad
    doc.recompute()
    wait(0.8)
    view = Gui.ActiveDocument.ActiveView
    view.viewIsometric()
    view.fitAll()
    wait(0.5)

    # -- chrome OFF: earlier placement exactly --------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, sk.Name)
    wait(0.3)
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    snapshot = QtCore.QRect(overlay().geometry())
    _rec.log("UI8_BASELINE overlay=%r tasks=%r"
             % (snapshot, tasks().geometry()))
    check("ui8_chrome_off_earlier_placement",
          Guided.guided_panel_open()
          and earlier_placement(snapshot)
          and Chrome.panel_placement_state() is None)
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    check("ui8_chrome_off_cancel_reaps",
          not Guided.guided_panel_open()
          and doc.getObject("Pad001") is None)

    # -- chrome ON: Extrude at the right edge ---------------------
    Chrome.set_chrome_enabled(True)
    wait(1.0)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, sk.Name)
    wait(0.3)
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    # The earlier-placement snapshot for this window size:
    # chrome-on baseline geometry differs from chrome-off
    # only by the ribbon height, so record it by switching
    # placement off and on again below; first prove placed.
    check("ui8_extrude_placed_right", placed("Extrude"),
          "overlay=%r central=%r title=%r"
          % (overlay().geometry(),
             mw.centralWidget().geometry(),
             tasks().windowTitle()))
    panel = PanelBase.get_active_panel()
    status = getattr(panel, "status_label", None)
    check("ui8_status_wraps_in_panel",
          status is not None and status.wordWrap()
          and status.width() <= Chrome.PANEL_PLACEMENT_WIDTH,
          "status width=%r" % (status.width()
                               if status else None,))

    # Collapse chevron really collapses, then expands.
    bar = Chrome.panel_title_bar()
    chevron = bar.findChild(QtWidgets.QToolButton)
    check("ui8_collapse_chevron_present",
          chevron is not None and chevron.isVisible()
          and chevron.toolTip() == "Collapse panel")
    chevron.click()
    wait(0.8)
    ok, _cancel = ok_cancel()
    check("ui8_collapse_narrows_panel",
          overlay().width() == Chrome.PANEL_COLLAPSED_WIDTH
          and Chrome.panel_placement_state()["collapsed"]
          and chevron.toolTip() == "Expand panel"
          and global_rect(ok).right()
          > global_rect(overlay()).right(),
          "overlay=%r" % (overlay().geometry(),))
    chevron.click()
    wait(0.8)
    check("ui8_expand_restores_panel", placed("Extrude"))

    # Switch OFF with the panel open: earlier placement
    # exactly; switch back ON: placed again.
    Chrome.set_panel_placement_enabled(False)
    wait(0.8)
    chrome_snapshot = QtCore.QRect(overlay().geometry())
    check("ui8_switch_off_earlier_placement",
          Guided.guided_panel_open()
          and earlier_placement(chrome_snapshot)
          and Chrome.panel_placement_state() is None,
          "overlay=%r title=%r box=%r edit=%r bar=%r tasks_w=%r"
          % (overlay().geometry(), tasks().windowTitle(),
             button_box().geometry(),
             button_box().parentWidget().geometry(),
             Chrome.panel_title_bar().isVisible()
             if Chrome.panel_title_bar() else None,
             tasks().width()))
    Chrome.set_panel_placement_enabled(True)
    wait(0.8)
    check("ui8_switch_reon_placed", placed("Extrude"))
    Chrome.set_panel_placement_enabled(False)
    wait(0.8)
    check("ui8_switch_off_snapshot_exact",
          earlier_placement(chrome_snapshot),
          "overlay=%r snapshot=%r"
          % (overlay().geometry(), chrome_snapshot))
    Chrome.set_panel_placement_enabled(True)
    wait(0.8)
    check("ui8_switch_reon_placed_again", placed("Extrude"))

    # Cancel reaps scrub-first and clears placement/title.
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    bar = Chrome.panel_title_bar()
    check("ui8_cancel_reaps_and_clears",
          not Guided.guided_panel_open()
          and doc.getObject("Pad001") is None
          and Chrome.panel_placement_state() is None
          and tasks().windowTitle() == "Tasks"
          and (bar is None or not bar.isVisible()))

    # -- Hole placed; marking-menu Cancel still works -------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, pad.Name, "Face6")
    wait(0.3)
    Gui.runCommand("Modern_Hole")
    wait(1.2)
    check("ui8_hole_placed_right", placed("Hole"),
          "title=%r" % (tasks().windowTitle(),))
    right_click(0.5, 0.5)
    menu = Chrome.marking_menu()
    linear_cancel = (menu.linear_buttons.get("cancel")
                     if menu else None)
    check("ui8_marking_menu_with_placed_panel",
          Chrome.marking_menu_visible()
          and linear_cancel is not None
          and linear_cancel.isEnabled())
    linear_cancel.click()
    wait(1.0)
    check("ui8_marking_cancel_closes_placed_panel",
          not Guided.guided_panel_open()
          and not any(o.TypeId == "PartDesign::Hole"
                      for o in doc.Objects))

    # -- Hole again: canvas pick, OK commits ----------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, pad.Name, "Face6")
    wait(0.3)
    Gui.runCommand("Modern_Hole")
    wait(1.2)
    gl = gl_widget()
    QTest.mouseClick(gl, QtCore.Qt.LeftButton,
                     QtCore.Qt.NoModifier,
                     QtCore.QPoint(gl.width() // 2,
                                   gl.height() // 2))
    wait(1.0)
    ok, _cancel = ok_cancel()
    ok_ready = ok is not None and ok.isEnabled()
    if ok_ready:
        ok.click()
        wait(1.2)
    check("ui8_ok_commits_from_bottom_right",
          ok_ready and not Guided.guided_panel_open()
          and any(o.TypeId == "PartDesign::Hole"
                  for o in doc.Objects),
          "ok_ready=%r objects=%r"
          % (ok_ready, [o.Name for o in doc.Objects]))

    # -- Fillet placed; Cancel reaps --------------------------------
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, pad.Name, "Edge1")
    wait(0.3)
    Gui.runCommand("Modern_Fillet")
    wait(1.2)
    check("ui8_fillet_placed_right", placed("Fillet"),
          "title=%r" % (tasks().windowTitle(),))
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    check("ui8_fillet_cancel_reaps",
          not Guided.guided_panel_open()
          and not any(o.TypeId == "PartDesign::Fillet"
                      for o in doc.Objects))

    # -- Edit reopen: same placement --------------------------------
    hole = None
    for obj in doc.Objects:
        if obj.TypeId == "PartDesign::Hole":
            hole = obj
    import ModernDisplayTimeline as Timeline

    Timeline.edit_feature(hole)
    wait(1.2)
    check("ui8_edit_reopen_placed", placed("Hole"),
          "panel=%r title=%r"
          % (Guided.guided_panel_open(),
             tasks().windowTitle()))
    if Guided.guided_panel_open():
        _ok, cancel = ok_cancel()
        cancel.click()
        wait(1.0)
    check("ui8_edit_cancel_closes",
          not Guided.guided_panel_open()
          and hole is not None
          and doc.getObject(hole.Name) is not None)

    # -- Assembly panel placed ---------------------------------------
    Gui.runCommand("Modern_AssemblyGround")
    wait(1.2)
    check("ui8_assembly_placed_right",
          placed("Ground component"),
          "title=%r" % (tasks().windowTitle(),))
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    check("ui8_assembly_cancel_closes",
          not Guided.guided_panel_open())

    # -- Form panel at the right edge --------------------------------
    Gui.runCommand("Modern_Form")
    wait(1.4)
    dock = form_dock()
    check("ui8_form_placed_right",
          dock is not None and dock.isVisible()
          and mw.dockWidgetArea(dock)
          == QtCore.Qt.RightDockWidgetArea
          and abs(dock.width()
                  - Chrome.PANEL_PLACEMENT_WIDTH) <= 2
          and dock.windowTitle() == "Form"
          and Chrome.form_title_bar() is not None
          and Chrome.form_title_bar().isVisible(),
          "area=%r geom=%r title=%r"
          % (mw.dockWidgetArea(dock) if dock else None,
             dock.geometry() if dock else None,
             dock.windowTitle() if dock else None))
    form_bar = Chrome.form_title_bar()
    form_chevron = form_bar.findChild(QtWidgets.QToolButton)
    form_chevron.click()
    wait(0.8)
    check("ui8_form_collapse",
          form_dock().width() <= Chrome.PANEL_COLLAPSED_WIDTH + 12
          and Chrome.form_placement_state()["collapsed"],
          "width=%r" % (form_dock().width(),))
    form_chevron.click()
    wait(0.8)
    check("ui8_form_expand",
          abs(form_dock().width()
              - Chrome.PANEL_PLACEMENT_WIDTH) <= 2
          and form_dock().isVisible())
    # Switch off: Form returns to the bottom and the guard
    # hides it, exactly as before UI-8; switch on does not
    # reopen it -- running Form again places it right.
    Chrome.set_panel_placement_enabled(False)
    wait(1.4)
    dock = form_dock()
    check("ui8_form_switch_off_earlier",
          dock is not None and not dock.isVisible()
          and mw.dockWidgetArea(dock)
          == QtCore.Qt.BottomDockWidgetArea
          and dock.windowTitle() == "Modern Form",
          "area=%r vis=%r title=%r"
          % (mw.dockWidgetArea(dock), dock.isVisible(),
             dock.windowTitle()))
    Chrome.set_panel_placement_enabled(True)
    wait(0.8)
    check("ui8_form_switch_on_stays_closed",
          not form_dock().isVisible())
    Gui.runCommand("Modern_Form")
    wait(1.2)
    check("ui8_form_reopen_placed_right",
          form_dock().isVisible()
          and mw.dockWidgetArea(form_dock())
          == QtCore.Qt.RightDockWidgetArea
          and form_dock().windowTitle() == "Form")
    form_dock().close()
    wait(0.8)
    check("ui8_form_close_hides", not form_dock().isVisible())

    # -- Sketch palette right-docked; coexistence -------------------
    Gui.ActiveDocument.setEdit(sk.Name, 0)
    wait(1.4)
    palette = palette_dock()
    ribbon = mw.findChild(QtWidgets.QDockWidget,
                          Chrome.RIBBON_DOCK_OBJECT_NAME)
    check("ui8_sketch_palette_right_docked",
          palette is not None and palette.isVisible()
          and mw.dockWidgetArea(palette)
          == QtCore.Qt.RightDockWidgetArea
          and palette.geometry().top()
          >= ribbon.geometry().bottom() - 2,
          "palette=%r ribbon=%r"
          % (palette.geometry() if palette else None,
             ribbon.geometry() if ribbon else None))
    check("ui8_sketch_finish", Sketch.finish_sketch() is True)
    wait(1.0)
    sk.ViewObject.Visibility = False
    if body.Tip is not None:
        body.Tip.ViewObject.Visibility = True
    doc.recompute()
    view.viewIsometric()
    view.fitAll()
    wait(0.6)
    Gui.Selection.clearSelection()
    Gui.Selection.addSelection(doc.Name, sk.Name)
    wait(0.3)
    Gui.runCommand("Modern_Extrude")
    wait(1.2)
    palette.show()
    wait(1.2)
    ok, cancel = ok_cancel()
    check("ui8_palette_coexists_with_panel",
          palette.isVisible() and Guided.guided_panel_open()
          and global_rect(overlay()).right()
          <= global_rect(palette).left() + 2
          and ok.isVisible() and cancel.isVisible()
          and global_rect(cancel).right()
          <= global_rect(palette).left() + 2,
          "overlay=%r palette=%r"
          % (global_rect(overlay()), global_rect(palette)))
    palette.hide()
    wait(1.2)
    check("ui8_panel_back_to_right_edge", placed("Extrude"))

    # -- Resize to 1366: no clipping ----------------------------------
    mw.resize(1366, 768)
    wait(1.4)
    ok, cancel = ok_cancel()
    panel = PanelBase.get_active_panel()
    status = getattr(panel, "status_label", None)
    mw_rect = global_rect(mw)
    check("ui8_resize_1366_no_clipping",
          overlay().width() == Chrome.PANEL_PLACEMENT_WIDTH
          and mw_rect.contains(global_rect(ok).center())
          and mw_rect.contains(global_rect(cancel).center())
          and global_rect(cancel).right() <= mw_rect.right()
          and status is not None and status.isVisible(),
          "overlay=%r mw=%r cancel=%r"
          % (global_rect(overlay()), mw_rect,
             global_rect(cancel)))
    mw.resize(1920, 1080)
    wait(1.4)
    check("ui8_resize_back_placed", placed("Extrude"))

    # -- Chrome off/on with the panel open ----------------------------
    Chrome.set_chrome_enabled(False)
    wait(1.2)
    check("ui8_chrome_off_panel_stays_open_earlier",
          Guided.guided_panel_open()
          and not Chrome.chrome_is_applied()
          and tasks().windowTitle() == "Tasks"
          and Chrome.panel_placement_state() is None
          and button_box().geometry().y() <= 12,
          "title=%r box=%r"
          % (tasks().windowTitle(), button_box().geometry()))
    Chrome.set_chrome_enabled(True)
    wait(1.2)
    check("ui8_chrome_reon_panel_placed", placed("Extrude"))
    _ok, cancel = ok_cancel()
    cancel.click()
    wait(1.0)
    check("ui8_final_cancel_reaps",
          not Guided.guided_panel_open()
          and doc.getObject("Pad001") is None)

    # -- Settings switch reachable --------------------------------------
    strip_dock = mw.findChild(QtWidgets.QDockWidget,
                              "ModernTaskStripDock")
    buttons = []
    if strip_dock is not None:
        buttons = [b for b in strip_dock.findChildren(
            QtWidgets.QPushButton)
            if b.objectName() == "ModernStrip_PanelPlacement"]
    check("ui8_settings_switch_reachable",
          len(buttons) == 1
          and buttons[0].text() == "Panel placement"
          and buttons[0].isCheckable(),
          "buttons=%r" % ([b.text() for b in buttons],))

    Chrome.set_chrome_enabled(False)
    wait(0.8)
    check("ui8_chrome_off_clean",
          not Chrome.chrome_is_applied()
          and Chrome.panel_placement_state() is None
          and Chrome.form_placement_state() is None)
except Exception as exc:
    import traceback
    _rec.gate_error("gate_ui8", exc)
    traceback.print_exc()

_rec.end_gate("gate_ui8")
_rec.finish()
