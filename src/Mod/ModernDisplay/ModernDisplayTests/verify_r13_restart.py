"""R-13 cross-restart gate: first-run shown flag persistence.

Run twice against the SAME HOME by run_gui_gates.py --suite r13:
phase "first" is a fresh profile -- the welcome banner must
show on activation; dismissing it persists the shown flag.
Phase "second" is a fresh FreeCAD process on that HOME -- the
banner must not show again, and the key map must still open.
A parameter read in the same process would not prove either.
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

_phase = _os.environ.get("MODERN_R13_PHASE", "first")
_rec = _harness.GateRecorder(
    "r13_restart_" + _phase, "VERIFY_R13_RESTART_RESULT",
    _os.environ.get("MODERN_GATE_RESULTS",
                    "/tmp/verify_r13_restart.results"))
check = _rec.check
poll = _harness.poll


def wait(s=1.0):
    end = time.time() + s
    while time.time() < end:
        Gui.updateGui(); QTest.qWait(50)


def run():
    import ModernDisplayFirstRun as FR

    Gui.activateWorkbench("ModernDisplayWorkbench")
    wait(1.2)
    mw = Gui.getMainWindow()
    banner = mw.findChild(QtWidgets.QWidget,
                          "ModernFirstRunBanner")
    check("g_r13r_banner_present", banner is not None)
    if banner is None:
        return
    if _phase == "first":
        check("g_r13r_first_run_banner_shows",
              banner.isVisible() and not FR.first_run_shown())
        dismiss = mw.findChild(QtWidgets.QPushButton,
                               "ModernFirstRunDismiss")
        QTest.mouseClick(dismiss, QtCore.Qt.LeftButton)
        wait(0.6)
        check("g_r13r_dismiss_hides_and_persists",
              not banner.isVisible() and FR.first_run_shown())
        param = App.ParamGet(FR.PARAM_GROUP).GetBool(
            FR.SHOWN_KEY, False)
        check("g_r13r_shown_flag_in_parameter", bool(param))
    else:
        check("g_r13r_banner_not_shown_after_restart",
              not banner.isVisible() and FR.first_run_shown())
        Gui.runCommand("ModernDisplay_KeyMap")
        wait(0.8)
        dlg = FR.key_map_dialog()
        check("g_r13r_keymap_still_reopenable",
              dlg is not None and dlg.isVisible())
        if dlg is not None:
            dlg.close(); wait(0.4)
        check("g_r13r_teaching_still_on",
              FR.teaching_enabled()
              and not FR.should_show_banner())


QtCore.QTimer.singleShot(180000, _rec.finish)
_rec.log("VERIFY_R13_RESTART_START phase=%s" % _phase)
_rec.begin_gate("gate_r13_restart")
try:
    run()
except Exception as _e:
    _rec.gate_error("gate_r13_restart", _e)
_rec.end_gate("gate_r13_restart")
_rec.finish()
