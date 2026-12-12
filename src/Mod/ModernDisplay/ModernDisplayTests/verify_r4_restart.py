"""R-4 cross-restart gate: quick-bar shown-subset persistence.

Run twice against the SAME HOME by run_gui_gates.py --suite r4:
phase "pin" (MODERN_R4_PHASE=pin) pins Pattern to the feature
set and Ellipse to the sketch set through the Add… picker;
phase "check" is a fresh FreeCAD process that must find both
pins on the bar, then proves remove + Undo and Reset.  This is
the persistence-across-restart acceptance check — a parameter
read in the same process would not prove it.
"""
import os as _os
import sys as _sys
import time

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtWidgets
from PySide6.QtTest import QTest

_here = _os.path.dirname(_os.path.abspath(__file__))
if _here not in _sys.path:
    _sys.path.insert(0, _here)
import gate_harness as _harness

_phase = _os.environ.get("MODERN_R4_PHASE", "pin")
_rec = _harness.GateRecorder(
    "r4_restart_" + _phase, "VERIFY_R4_RESTART_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r4_restart.results"))
check = _rec.check
poll = _harness.poll


def _open_picker(bar):
    add = bar.findChild(QtWidgets.QPushButton, "ModernQuickBarAdd")
    if add is None:
        return None
    QTest.mouseClick(add, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(500)
    Gui.updateGui()
    return bar.picker_menu()


def _click_picker(menu, group, command, button):
    if menu is None:
        return False
    group_action = None
    submenu = None
    for action in menu.actions():
        if action.menu() is not None and action.text() == group:
            group_action = action
            submenu = action.menu()
    if group_action is None or submenu is None:
        return False
    rect = menu.actionGeometry(group_action)
    QTest.mouseMove(menu, rect.center())
    Gui.updateGui()
    QTest.qWait(700)
    Gui.updateGui()
    if not submenu.isVisible():
        menu.setActiveAction(group_action)
        QTest.keyClick(menu, QtCore.Qt.Key_Right)
        Gui.updateGui()
        QTest.qWait(500)
        Gui.updateGui()
    if not submenu.isVisible():
        group_action.trigger()
        Gui.updateGui()
        QTest.qWait(500)
        Gui.updateGui()
    if not submenu.isVisible():
        return False
    action = None
    for candidate in submenu.actions():
        if candidate.data() == command:
            action = candidate
    if action is None:
        return False
    rect = submenu.actionGeometry(action)
    QTest.mouseClick(submenu, button, QtCore.Qt.NoModifier,
                     rect.center())
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    return True


def _make_sketch_in_edit():
    for name in list(App.listDocuments()):
        App.closeDocument(name)
    Gui.updateGui()
    Gui.runCommand("Std_New")
    Gui.updateGui()
    time.sleep(0.5)
    doc = App.ActiveDocument
    body = doc.addObject("PartDesign::Body", "Body")
    doc.recompute()
    sk = body.newObject("Sketcher::SketchObject", "Sketch")
    plane = None
    for obj in body.Origin.OriginFeatures:
        if getattr(obj, "Role", "") == "XY_Plane" \
                or obj.Name == "XY_Plane":
            plane = obj
    sk.AttachmentSupport = [(plane, "")]
    sk.MapMode = "FlatFace"
    doc.recompute()
    Gui.updateGui()
    Gui.ActiveDocument.getObject(sk.Name).doubleClicked()
    Gui.updateGui()
    time.sleep(0.8)
    Gui.updateGui()
    return doc, sk


def run():
    import ModernDisplayQuickBar as Q
    from PySide import QtGui

    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(1.0)
    Gui.updateGui()
    mw = Gui.getMainWindow()
    Q.set_quick_bar(True)

    if _phase == "pin":
        Q.reset_commands("feature")
        Q.reset_commands("sketch")
        Q.clear_undo()
        bar = Q.show_quick_bar(
            mw.mapToGlobal(QtCore.QPoint(500, 300)), mode="feature")
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
        check("g_r4r_bar_present",
              bar is not None and bar.isVisible())
        if bar is None:
            _rec.skip("g-r4r", "quick bar did not appear")
            return
        check("g_r4r_defaults_before_pin",
              Q.commands_for_mode("feature")
              == list(Q.DEFAULT_FEATURE_COMMANDS)
              and Q.commands_for_mode("sketch")
              == list(Q.DEFAULT_SKETCH_COMMANDS))
        menu = _open_picker(bar)
        clicked = _click_picker(
            menu, "Solid", "Modern_Pattern", QtCore.Qt.RightButton)
        check("g_r4r_pattern_pinned_via_picker",
              clicked
              and "Modern_Pattern" in bar.commands_shown()
              and "Modern_Pattern" in Q.commands_for_mode("feature"))
        param = App.ParamGet(Q.PARAM_GROUP).GetString(
            Q.FEATURE_KEY, "")
        check("g_r4r_pattern_persisted_in_parameter",
              "Modern_Pattern" in param, "param=%r" % param)
        Q.hide_quick_bar()

        _make_sketch_in_edit()
        check("g_r4r_sketch_mode",
              poll(lambda: Q.current_mode() == "sketch",
                   timeout=5.0),
              "mode=%s" % Q.current_mode())
        bar = Q.show_quick_bar(
            mw.mapToGlobal(QtCore.QPoint(500, 300)))
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
        menu = _open_picker(bar)
        clicked = _click_picker(
            menu, "Sketch tools", "Modern_Ellipse",
            QtCore.Qt.LeftButton)
        check("g_r4r_ellipse_pinned_via_picker",
              clicked and bar is not None
              and "Modern_Ellipse" in bar.commands_shown()
              and "Modern_Ellipse" in Q.commands_for_mode("sketch"))
        param = App.ParamGet(Q.PARAM_GROUP).GetString(
            Q.SKETCH_KEY, "")
        check("g_r4r_ellipse_persisted_in_parameter",
              "Modern_Ellipse" in param, "param=%r" % param)
        Q.hide_quick_bar()
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        Gui.updateGui()
    else:
        bar = Q.show_quick_bar(
            mw.mapToGlobal(QtCore.QPoint(500, 300)), mode="feature")
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
        check("g_r4r_bar_present",
              bar is not None and bar.isVisible())
        if bar is None:
            _rec.skip("g-r4r", "quick bar did not appear")
            return
        check("g_r4r_pattern_survived_restart",
              "Modern_Pattern" in Q.commands_for_mode("feature")
              and "Modern_Pattern" in bar.commands_shown(),
              "shown=%s" % (bar.commands_shown(),))
        pattern = bar.button_for("Modern_Pattern")
        if pattern is not None:
            QtWidgets.QApplication.sendEvent(
                pattern,
                QtGui.QContextMenuEvent(
                    QtGui.QContextMenuEvent.Mouse,
                    QtCore.QPoint(5, 5)))
            Gui.updateGui()
            QTest.qWait(400)
            Gui.updateGui()
        undo = bar.findChild(QtWidgets.QPushButton,
                             "ModernQuickBarUndo")
        check("g_r4r_remove_after_restart",
              "Modern_Pattern" not in bar.commands_shown()
              and undo is not None and undo.isVisible())
        if undo is not None and undo.isVisible():
            QTest.mouseClick(undo, QtCore.Qt.LeftButton)
            Gui.updateGui()
            QTest.qWait(300)
            Gui.updateGui()
        check("g_r4r_undo_after_restart",
              "Modern_Pattern" in bar.commands_shown()
              and "Modern_Pattern" in Q.commands_for_mode("feature"))
        Q.hide_quick_bar()

        _make_sketch_in_edit()
        check("g_r4r_sketch_mode",
              poll(lambda: Q.current_mode() == "sketch",
                   timeout=5.0),
              "mode=%s" % Q.current_mode())
        bar = Q.show_quick_bar(
            mw.mapToGlobal(QtCore.QPoint(500, 300)))
        Gui.updateGui()
        QTest.qWait(300)
        Gui.updateGui()
        check("g_r4r_ellipse_survived_restart",
              bar is not None
              and "Modern_Ellipse" in Q.commands_for_mode("sketch")
              and "Modern_Ellipse" in bar.commands_shown(),
              "shown=%s" % (bar.commands_shown() if bar else None,))
        Q.hide_quick_bar()
        try:
            Gui.Control.closeDialog()
        except Exception:
            pass
        Gui.updateGui()
        Q.reset_commands("feature")
        Q.reset_commands("sketch")
        Q.clear_undo()
        check("g_r4r_reset_restores_defaults",
              Q.commands_for_mode("feature")
              == list(Q.DEFAULT_FEATURE_COMMANDS)
              and Q.commands_for_mode("sketch")
              == list(Q.DEFAULT_SKETCH_COMMANDS))


QtCore.QTimer.singleShot(180000, _rec.finish)
_rec.log("VERIFY_R4_RESTART_START phase=%s" % _phase)
_rec.begin_gate("gate_r4_restart")
try:
    run()
except Exception as _e:
    _rec.gate_error("gate_r4_restart", _e)
_rec.end_gate("gate_r4_restart")
_rec.finish()
