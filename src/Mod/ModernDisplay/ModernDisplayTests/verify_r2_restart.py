"""R-2 cross-restart gate: shown-list persistence.

Run twice against the SAME HOME by run_gui_gates.py --suite r2:
phase "pin" (MODERN_R2_PHASE=pin) right-click-pins Split Body
from the More overflow; phase "check" is a fresh FreeCAD process
that must find the pin in the shown list and the button visible,
then unpins and resets.  This is the persistence-across-restart
acceptance check — a parameter read in the same process would
not prove it.
"""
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

_phase = _os.environ.get("MODERN_R2_PHASE", "pin")
_rec = _harness.GateRecorder(
    "r2_restart_" + _phase, "VERIFY_R2_RESTART_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r2_restart.results"))
check = _rec.check
poll = _harness.poll


def _overflow_menu(mw):
    more = mw.findChild(QtWidgets.QPushButton, "ModernStrip_More")
    if more is None:
        return None
    menu = mw.findChild(QtWidgets.QMenu, "ModernStrip_MoreMenu")
    if menu is not None and menu.isVisible():
        return menu
    QTest.mouseClick(more, QtCore.Qt.LeftButton)
    Gui.updateGui()
    QTest.qWait(400)
    Gui.updateGui()
    return mw.findChild(QtWidgets.QMenu, "ModernStrip_MoreMenu")


def _overflow_action(mw, command):
    menu = _overflow_menu(mw)
    if menu is None:
        return None, None
    for action in menu.actions():
        if action.data() == command:
            return menu, action
    return menu, None


def run():
    import ModernDisplayTaskStrip as T
    from PySide import QtGui

    Gui.activateWorkbench("ModernDisplayWorkbench")
    Gui.updateGui()
    time.sleep(1.0)
    Gui.updateGui()
    mw = Gui.getMainWindow()
    dock = mw.findChild(QtWidgets.QDockWidget,
                        "ModernTaskStripDock")
    check("g_r2r_strip_present", dock is not None)
    if dock is None:
        _rec.skip("g-r2r", "no task strip dock")
        return
    split_btn = mw.findChild(
        QtWidgets.QPushButton, "ModernStrip_Modern_SplitBody")

    if _phase == "pin":
        T.reset_shown("feature")
        T.reset_shown("sketch")
        Gui.updateGui()
        QTest.qWait(700)
        Gui.updateGui()
        check("g_r2r_defaults_before_pin",
              T.shown_commands("feature")
              == list(T.DEFAULT_SHOWN["feature"]))
        menu, action = _overflow_action(mw, "Modern_SplitBody")
        check("g_r2r_split_in_overflow", action is not None)
        if action is not None and menu is not None:
            rect = menu.actionGeometry(action)
            QTest.mouseClick(menu, QtCore.Qt.RightButton,
                             QtCore.Qt.NoModifier, rect.center())
            Gui.updateGui()
            QTest.qWait(400)
            Gui.updateGui()
            menu.hide()
        check("g_r2r_pin_via_rightclick",
              "Modern_SplitBody" in T.shown_commands("feature"))
        param = App.ParamGet(T._SHOWN_PARAM_GROUP).GetString(
            T._SHOWN_KEYS["feature"], "")
        check("g_r2r_pin_persisted_in_parameter",
              "Modern_SplitBody" in param, "param=%r" % param)
    else:
        check("g_r2r_pin_survived_restart",
              "Modern_SplitBody" in T.shown_commands("feature"),
              "shown=%s" % (T.shown_commands("feature"),))
        check("g_r2r_pinned_button_visible",
              poll(lambda: split_btn is not None
                   and split_btn.isVisible(), timeout=5.0))
        check("g_r2r_sketch_list_untouched",
              T.shown_commands("sketch")
              == list(T.DEFAULT_SHOWN["sketch"]))
        if split_btn is not None:
            QtWidgets.QApplication.sendEvent(
                split_btn,
                QtGui.QContextMenuEvent(
                    QtGui.QContextMenuEvent.Mouse,
                    QtCore.QPoint(5, 5)))
            Gui.updateGui()
            QTest.qWait(400)
            Gui.updateGui()
        check("g_r2r_unpin_via_rightclick",
              "Modern_SplitBody" not in T.shown_commands("feature")
              and split_btn is not None
              and not split_btn.isVisible())
        T.reset_shown("feature")
        check("g_r2r_reset_restores_defaults",
              T.shown_commands("feature")
              == list(T.DEFAULT_SHOWN["feature"]))


QtCore.QTimer.singleShot(180000, _rec.finish)
_rec.log("VERIFY_R2_RESTART_START phase=%s" % _phase)
_rec.begin_gate("gate_r2_restart")
try:
    run()
except Exception as _e:
    _rec.gate_error("gate_r2_restart", _e)
_rec.end_gate("gate_r2_restart")
_rec.finish()
